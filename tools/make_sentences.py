"""Curate a sentence corpus for Harshe Lab recording.

Pulls Hausa sentences from a text source (one per line, or metadata.csv
`id|speaker|text` format), retranscribes each with `boko2harshe`, filters
by length and confidence, and writes the result to
`data/sentences-ha.jsonl`. Each row is one prompt:

    {"id": "s0001", "boko": "Sannu da zuwa.",
     "harshe": "<PUA string>", "confidence": 0.88,
     "source": "fleurs:00001"}

The output file is read by `tools/lab.py` when it builds the prompt
catalogue, so a fresh Lab launch picks up the new sentences automatically.

Usage:
    python tools/make_sentences.py --from /path/to/metadata.csv --out data/sentences-ha.jsonl
    python tools/make_sentences.py --from sentences.txt --limit 200
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from boko2harshe import sentence_confidence, transliterate_text, _iter_lines
from lexicon import Lexicon

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "sentences-ha.jsonl"


def _word_count(text: str) -> int:
    return len(re.findall(r"[^\s]+", text))


def _is_eligible(text: str, min_words: int, max_words: int) -> bool:
    n = _word_count(text)
    if not (min_words <= n <= max_words):
        return False
    if re.search(r"[0-9]", text):
        return False   # drop numerals; the Lab is not a number reader yet
    if re.search(r"[^\w\s.,!?;:'’\"()\-–—ƁƊƘƳɓɗƙƴ]", text):
        return False   # drop URLs, @ handles, symbols
    return True


def curate(source: Path, out: Path, limit: int,
           min_words: int = 4, max_words: int = 18,
           min_confidence: float = 0.5, seed: int = 42) -> None:
    lex = Lexicon.load_or_build()
    rng = random.Random(seed)
    pool: list[tuple[str, str]] = []
    for ident, text in _iter_lines(source, None):
        text = text.strip()
        if _is_eligible(text, min_words, max_words):
            pool.append((ident, text))
    rng.shuffle(pool)

    kept: list[dict] = []
    seen_prefix: set[str] = set()
    for ident, text in pool:
        prefix = text[:40].lower()
        if prefix in seen_prefix:
            continue
        seen_prefix.add(prefix)
        harshe, results = transliterate_text(text, lex)
        confidence = sentence_confidence(results)
        if confidence < min_confidence:
            continue
        kept.append({
            "id": f"s{len(kept)+1:04d}",
            "boko": text,
            "harshe": harshe,
            "confidence": confidence,
            "source": f"{source.stem}:{ident}",
        })
        if len(kept) >= limit:
            break

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for row in kept:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    avg_conf = round(sum(r["confidence"] for r in kept) / max(1, len(kept)), 3)
    print(f"wrote {len(kept)} sentences to {out}, avg confidence {avg_conf}")


def _cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--from", dest="source", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--min-words", type=int, default=4)
    parser.add_argument("--max-words", type=int, default=18)
    parser.add_argument("--min-confidence", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv[1:])
    curate(args.source, args.out, args.limit, args.min_words, args.max_words,
           args.min_confidence, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
