"""Transliterate plain, untoned Boko text into Harshe at corpus scale.

Standard Boko (`sannu`, `daga`, `ruwa`) does not write tone or vowel length,
so a single Boko spelling can map to several different Hausa words. A TTS
model trained on this ambiguous input has no reliable way to choose a
pronunciation. This tool retranscribes plain Boko into Harshe, where every
contrastive sound is written, so the resulting text is a one-to-one guide
to how each word should be pronounced.

Strategy, per token:

    1. Look it up in the lexicon (`tools/lexicon.py`), built from Kaikki
       IPA, curated overrides and marked HausaDictionary.com headwords.
       Exact dictionary matches are high confidence.
    2. If a word is present only in a tone-marked Boko form in the source
       text (`à`, `â`, `ā`, `aa`...), the existing translit.to_harshe
       rules are used directly - the user wrote the pronunciation already.
    3. Otherwise apply a conservative fallback that preserves every
       consonant and vowel, treats all vowels as High and short, and
       flags the word as low-confidence.

Homographs (several lexicon entries sharing the same Boko spelling,
e.g. `sannu` for both "hello" and "carefulness") emit the most frequent
sense's Harshe and record the alternatives so downstream tooling can
show them to a human reviewer.

Typical use:
    python tools/boko2harshe.py "Sannu da zuwa Birnin Sokoto"
    python tools/boko2harshe.py --file sentences.txt --out sentences.harshe.tsv
    python tools/boko2harshe.py --stats data/kaikki-hausa.jsonl
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lexicon import Lexicon, _strip_marks
from translit import to_harshe, from_harshe


# Any token that contains at least one letter character is retranscribed; all
# non-letter runs (punctuation, digits, spaces) are passed through unchanged.
TOKEN_RE = re.compile(r"[\w'’ʼ̀-̂̄ɓɗƙƴƁƊƘƳ]+|\s+|[^\w\s]+", re.UNICODE)

TONE_LENGTH_MARKS = {"̀", "́", "̂", "̄", "ː"}


@dataclass
class TokenResult:
    source: str          # the original Boko token
    harshe: str          # the Harshe (PUA) rendering
    confidence: float    # 0.0 .. 1.0
    tag: str             # "dict-ipa" | "dict-canonical" | "dict-hausadict" | "user-marked" | "fallback" | "passthrough"
    gloss: str = ""      # gloss for the chosen sense, when known
    alternates: list[dict] | None = None  # other lexicon candidates, if any


def _has_pronunciation_marks(token: str) -> bool:
    """True when the input already carries tone or length information."""
    nfd = unicodedata.normalize("NFD", token)
    if any(c in TONE_LENGTH_MARKS for c in nfd):
        return True
    # Doubled vowels are long in Boko: "baaba", "ruwa" vs "gàrī".
    stripped = _strip_marks(token)
    return bool(re.search(r"([aeiou])\1", stripped))


def _is_word(token: str) -> bool:
    return bool(re.search(r"[A-Za-zɓɗƙƴƁƊƘƳ]", token))


def _fallback_harshe(boko: str) -> str:
    """Conservative Boko -> Harshe when the word is not in the lexicon.

    We do not invent tone or length: we pass the input through to_harshe,
    which already handles Boko digraphs (sh, ts, kw, ...), special letters
    (ɓ, ɗ, ƙ, ƴ) and length/tone marks when they happen to be present.
    The result encodes every segment but leaves tone/length unmarked where
    the input was unmarked, which the TTS model will see as a conservative
    default rather than a confident claim.
    """
    return to_harshe(boko)


def transliterate_token(token: str, lex: Lexicon) -> TokenResult:
    """Retranscribe a single Boko token into Harshe with provenance."""
    if not _is_word(token):
        return TokenResult(source=token, harshe=token, confidence=1.0, tag="passthrough")

    # The input already has tone/length marks: trust them, use translit directly.
    if _has_pronunciation_marks(token):
        return TokenResult(source=token, harshe=to_harshe(token), confidence=0.95,
                            tag="user-marked")

    candidates = lex.lookup(token)
    if candidates:
        best = lex.best(token)
        alternates = []
        if best is not None:
            seen = {best["harshe"]}
            for c in candidates:
                if c["harshe"] in seen:
                    continue
                seen.add(c["harshe"])
                alternates.append({"harshe": c["harshe"], "gloss": c.get("gloss", "")})
        tag = f"dict-{best.get('source','?')}" if best else "dict"
        confidence = 1.0 if not alternates else 0.75  # ambiguous homograph
        return TokenResult(source=token, harshe=best["harshe"] if best else token,
                            confidence=confidence, tag=tag,
                            gloss=best.get("gloss", "") if best else "",
                            alternates=alternates or None)

    return TokenResult(source=token, harshe=_fallback_harshe(token),
                        confidence=0.35, tag="fallback",
                        gloss=lex.meaning(token) if hasattr(lex, "meaning") else "")


def transliterate_text(text: str, lex: Lexicon) -> tuple[str, list[TokenResult]]:
    """Retranscribe a full sentence or paragraph; returns (harshe, per_token)."""
    parts: list[str] = []
    results: list[TokenResult] = []
    for match in TOKEN_RE.finditer(text):
        token = match.group(0)
        result = transliterate_token(token, lex)
        parts.append(result.harshe)
        results.append(result)
    return "".join(parts), results


def sentence_confidence(results: Iterable[TokenResult]) -> float:
    """Average confidence over the content words (passthrough tokens ignored)."""
    words = [r.confidence for r in results if r.tag != "passthrough"]
    return round(sum(words) / len(words), 3) if words else 0.0


def token_payload(result: TokenResult) -> dict:
    """JSON-friendly view of one token for the web UI."""
    return {
        "source": result.source,
        "harshe": result.harshe,
        "latin": from_harshe(result.harshe),
        "confidence": result.confidence,
        "tag": result.tag,
        "gloss": result.gloss,
        "alternates": [
            {
                "harshe": alt["harshe"],
                "latin": from_harshe(alt["harshe"]),
                "gloss": alt.get("gloss", ""),
            }
            for alt in (result.alternates or [])
        ],
    }


def transliterate_report(text: str, lex: Lexicon) -> dict:
    """Transliterate text and return the Harshe string plus per-token details."""
    harshe, results = transliterate_text(text, lex)
    return {
        "boko": text,
        "harshe": harshe,
        "confidence": sentence_confidence(results),
        "report": _render_report(results),
        "tokens": [token_payload(r) for r in results],
    }


def _iter_lines(path: Path, column: str | None) -> Iterable[tuple[str, str]]:
    """Yield (id, text) pairs from several text layouts.

    Pipe-delimited lines (`id|speaker|text`, the format used by both Piper
    and our FLEURS extract) win over the `.csv` extension, since Kaggle TTS
    datasets are routinely named `metadata.csv` while being pipe-delimited.
    Comma-separated files with a header row are read via `csv.DictReader`
    when `column` is given. Plain text is one sentence per line.
    """
    with path.open(encoding="utf-8") as fh:
        first = fh.readline()
    if first and "|" in first and (column is None or column not in first):
        with path.open(encoding="utf-8") as fh:
            for i, raw in enumerate(fh, 1):
                if not raw.strip():
                    continue
                parts = raw.rstrip("\n").split("|")
                yield parts[0] if parts[0] else str(i), parts[-1]
        return
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for i, row in enumerate(reader, 1):
                text = row[column] if column else next(iter(row.values()))
                yield row.get("id", str(i)), text.strip()
        return
    with path.open(encoding="utf-8") as fh:
        for i, raw in enumerate(fh, 1):
            if raw.strip():
                yield str(i), raw.strip()


def _render_report(results: list[TokenResult]) -> dict:
    counts: dict[str, int] = {}
    for r in results:
        counts[r.tag] = counts.get(r.tag, 0) + 1
    return {
        "tokens": len(results),
        "confidence": sentence_confidence(results),
        "tag_counts": counts,
    }


def _cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("text", nargs="?", help="Boko text to retranscribe")
    parser.add_argument("--file", type=Path, help="Retranscribe lines of a file")
    parser.add_argument("--column", help="For CSV input: name of the text column")
    parser.add_argument("--out", type=Path, help="TSV output: id, boko, harshe, confidence, tags")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of plain output")
    parser.add_argument("--stats", type=Path, help="Measure coverage against the given corpus")
    args = parser.parse_args(argv[1:])

    lex = Lexicon.load_or_build()

    if args.stats:
        totals = {"tokens": 0, "words": 0}
        tag_totals: dict[str, int] = {}
        for _, line in _iter_lines(args.stats, args.column):
            _, results = transliterate_text(line, lex)
            totals["tokens"] += len(results)
            for r in results:
                tag_totals[r.tag] = tag_totals.get(r.tag, 0) + 1
                if r.tag != "passthrough":
                    totals["words"] += 1
        words = totals["words"] or 1
        covered = sum(v for k, v in tag_totals.items() if k.startswith("dict-") or k == "user-marked")
        print(json.dumps({
            "corpus": str(args.stats),
            "tokens": totals["tokens"],
            "words": totals["words"],
            "coverage": round(covered / words, 3),
            "tag_counts": tag_totals,
        }, indent=2, ensure_ascii=False))
        return 0

    if args.file:
        rows = []
        for ident, line in _iter_lines(args.file, args.column):
            harshe, results = transliterate_text(line, lex)
            rows.append({
                "id": ident,
                "boko": line,
                "harshe": harshe,
                "confidence": sentence_confidence(results),
                "tags": [r.tag for r in results if r.tag != "passthrough"],
            })
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh, delimiter="\t")
                writer.writerow(["id", "boko", "harshe", "confidence", "tag_summary"])
                for row in rows:
                    tag_counts: dict[str, int] = {}
                    for t in row["tags"]:
                        tag_counts[t] = tag_counts.get(t, 0) + 1
                    summary = ",".join(f"{k}={v}" for k, v in sorted(tag_counts.items()))
                    writer.writerow([row["id"], row["boko"], row["harshe"],
                                      row["confidence"], summary])
            print(f"wrote {len(rows)} rows -> {args.out}")
        else:
            for row in rows:
                if args.json:
                    print(json.dumps(row, ensure_ascii=False))
                else:
                    print(f"{row['id']}\t{row['confidence']}\t{row['harshe']}")
        return 0

    if not args.text:
        parser.print_help(sys.stderr)
        return 1

    harshe, results = transliterate_text(args.text, lex)
    if args.json:
        print(json.dumps({
            "boko": args.text,
            "harshe": harshe,
            "confidence": sentence_confidence(results),
            "tokens": [r.__dict__ for r in results],
            "report": _render_report(results),
        }, ensure_ascii=False, indent=2))
        return 0

    print(harshe)
    print(f"# confidence={sentence_confidence(results)}", file=sys.stderr)
    for r in results:
        if r.tag == "passthrough":
            continue
        back = from_harshe(r.harshe)
        extra = f"  ({r.gloss})" if r.gloss else ""
        alt = f"  alt: {', '.join(a['harshe']+'='+(a['gloss'] or '?') for a in r.alternates)}" if r.alternates else ""
        print(f"  {r.source!r:>20} -> {back!r:<22} {r.tag:<16} c={r.confidence}{extra}{alt}",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
