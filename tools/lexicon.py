"""Canonical Boko -> Harshe lexicon derived from the Kaikki Hausa dictionary.

Builds a word-indexed lexicon from `data/kaikki-hausa.jsonl`. For each entry we
prefer the phonemic IPA (/slashes/) since it carries tone and length
unambiguously; we fall back to the Wiktionary tone-marked canonical Boko form
when IPA is unavailable. The result is cached as `data/lexicon-ha.json`.

Typical use:
    from lexicon import Lexicon
    lex = Lexicon.load_or_build()
    entry = lex.lookup("ruwa")                  # [{'harshe': '<PUA>', 'ipa': ...}, ...]
    entry_or_none = lex.best("ruwa")            # single best candidate
    text, tag = lex.best_harshe("ruwa")         # ('<PUA>', 'dict')

Rebuild with:
    python tools/lexicon.py --build
    python tools/lexicon.py --stats
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ipa2harshe import ipa_to_harshe
from translit import to_harshe

ROOT = Path(__file__).resolve().parent.parent
KAIKKI = ROOT / "data" / "kaikki-hausa.jsonl"
OVERRIDES = ROOT / "data" / "overrides-ha.json"
CACHE = ROOT / "data" / "lexicon-ha.json"


def _strip_marks(word: str) -> str:
    """Case-fold and strip combining tone/length marks, keep base letters."""
    nfd = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in nfd if unicodedata.combining(c) == 0).strip()


def _extract_canonical_boko(entry: dict) -> str | None:
    """Pick the tone-marked canonical form from Wiktionary's `forms`."""
    for form in entry.get("forms", []) or []:
        tags = form.get("tags", []) or []
        if "canonical" in tags:
            text = form.get("form", "").strip()
            if text:
                return text
    head = (entry.get("head_templates") or [{}])[0].get("args", {})
    return (head.get("head") or "").strip() or None


def _extract_phonemic_ipa(entry: dict) -> str | None:
    """Return the first /phonemic/ IPA value, preferring Standard Kano Hausa."""
    sounds = entry.get("sounds") or []
    scored: list[tuple[int, str]] = []
    for s in sounds:
        ipa = (s.get("ipa") or "").strip()
        if not ipa.startswith("/"):
            continue
        note = (s.get("note") or "").lower()
        rank = 0 if "kano" in note else 1
        scored.append((rank, ipa))
    if not scored:
        return None
    scored.sort()
    return scored[0][1]


def _gloss(entry: dict) -> str:
    for sense in entry.get("senses") or []:
        for g in sense.get("glosses") or []:
            if g:
                return g
    return ""


def _build_candidate(entry: dict) -> dict | None:
    """Return a single canonical lexicon entry, or None if nothing usable."""
    word = (entry.get("word") or "").strip()
    if not word:
        return None
    ipa = _extract_phonemic_ipa(entry)
    harshe, unknown, source = "", [], ""
    if ipa:
        harshe, unknown = ipa_to_harshe(ipa)
        source = "ipa"
    if not harshe or unknown:
        canonical = _extract_canonical_boko(entry)
        if canonical:
            harshe = to_harshe(canonical)
            source = source or "canonical"
            unknown = []
    if not harshe:
        return None
    return {
        "word": word,
        "stem": _strip_marks(word),
        "harshe": harshe,
        "ipa": ipa or "",
        "pos": entry.get("pos") or "",
        "gloss": _gloss(entry),
        "source": source,
        "unknown": unknown,
    }


def _load_override_candidates(path: Path) -> list[dict]:
    """Turn the hand-curated overrides file into lexicon candidates."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    out: list[dict] = []
    for item in data.get("entries", []) or []:
        marked = item.get("marked") or item.get("boko", "")
        harshe = to_harshe(marked)
        if not harshe:
            continue
        out.append({
            "word": marked,
            "stem": _strip_marks(item.get("boko", marked)),
            "harshe": harshe,
            "ipa": "",
            "pos": item.get("pos", ""),
            "gloss": item.get("gloss", ""),
            "source": "override",
            "unknown": [],
        })
    return out


def build(path: Path = KAIKKI, overrides: Path = OVERRIDES) -> dict:
    """Scan Kaikki JSONL and emit a structured lexicon.

    The lexicon is indexed by base (tone-stripped) Boko form so a plain-Boko
    input sentence can be looked up. One base form may map to several
    candidates (homographs, tone contrasts, variant IPA); callers decide how
    to pick between them.

    Entries from `data/overrides-ha.json` are added first so they come out
    ahead of any Kaikki fallback for the same stem.
    """
    stems: dict[str, list[dict]] = {}
    skipped = 0
    override_stems = set()
    for cand in _load_override_candidates(overrides):
        stems.setdefault(cand["stem"], []).append(cand)
        override_stems.add(cand["stem"])
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            cand = _build_candidate(entry)
            if not cand:
                skipped += 1
                continue
            stems.setdefault(cand["stem"], []).append(cand)
    lex = {
        "meta": {
            "source": str(path.name),
            "overrides": str(overrides.name),
            "entry_count": sum(len(v) for v in stems.values()),
            "stem_count": len(stems),
            "override_stems": len(override_stems),
            "skipped": skipped,
        },
        "stems": stems,
    }
    return lex


def save(lex: dict, path: Path = CACHE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(lex, fh, ensure_ascii=False, indent=1, sort_keys=True)


class Lexicon:
    """Convenience wrapper around a built lexicon dict."""

    def __init__(self, data: dict):
        self.data = data
        self.stems: dict[str, list[dict]] = data.get("stems", {})
        self.meta: dict = data.get("meta", {})

    @classmethod
    def load(cls, path: Path = CACHE) -> "Lexicon":
        with path.open(encoding="utf-8") as fh:
            return cls(json.load(fh))

    @classmethod
    def load_or_build(cls, path: Path = CACHE, source: Path = KAIKKI) -> "Lexicon":
        if path.exists():
            return cls.load(path)
        lex = build(source)
        save(lex, path)
        return cls(lex)

    def lookup(self, boko_word: str) -> list[dict]:
        """Return every candidate for a plain or tone-marked Boko word."""
        return list(self.stems.get(_strip_marks(boko_word), []))

    def best(self, boko_word: str) -> dict | None:
        """Pick the best single candidate.

        Overrides are curated for Standard Kano Hausa and win over Kaikki-sourced
        entries. Within Kaikki, phonemic IPA beats the canonical Boko form.
        """
        candidates = self.lookup(boko_word)
        if not candidates:
            return None
        order = {"override": 0, "ipa": 1, "canonical": 2}
        candidates = sorted(candidates, key=lambda c: order.get(c.get("source"), 9))
        return candidates[0]

    def best_harshe(self, boko_word: str) -> tuple[str, str]:
        """Return (harshe_text, provenance tag).

        Provenance tags:
            dict-override  - from the curated overrides-ha.json file
            dict-ipa       - from Kaikki, Harshe derived from phonemic IPA
            dict-canonical - from Kaikki, Harshe derived from tone-marked Boko
            none           - not in lexicon
        """
        c = self.best(boko_word)
        if not c:
            return "", "none"
        return c["harshe"], f"dict-{c.get('source','')}"

    def homographs(self) -> Iterable[tuple[str, list[dict]]]:
        """Base forms with more than one distinct Harshe candidate."""
        for stem, cands in self.stems.items():
            distinct = {c["harshe"] for c in cands}
            if len(distinct) > 1:
                yield stem, cands


def _cli(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--build":
        src = Path(argv[2]) if len(argv) > 2 else KAIKKI
        lex = build(src)
        save(lex)
        print(f"wrote {CACHE} with {lex['meta']['entry_count']} entries "
              f"across {lex['meta']['stem_count']} base forms "
              f"({lex['meta']['skipped']} entries skipped)")
        return 0
    if len(argv) >= 2 and argv[1] == "--stats":
        lex = Lexicon.load_or_build()
        print("entries:", lex.meta.get("entry_count"))
        print("base forms:", lex.meta.get("stem_count"))
        print("homograph base forms:", sum(1 for _ in lex.homographs()))
        return 0
    if len(argv) >= 2 and argv[1] == "--lookup" and len(argv) > 2:
        lex = Lexicon.load_or_build()
        for word in argv[2:]:
            cands = lex.lookup(word)
            print(f"{word!r}: {len(cands)} candidate(s)")
            for c in cands:
                print(f"  harshe={c['harshe']!r} source={c['source']} "
                      f"ipa={c['ipa']!r} gloss={c['gloss']!r}")
        return 0
    print("usage:\n"
          "  python tools/lexicon.py --build [path/to/kaikki-hausa.jsonl]\n"
          "  python tools/lexicon.py --stats\n"
          "  python tools/lexicon.py --lookup word [word ...]", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
