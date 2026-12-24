"""Canonical Boko -> Harshe lexicon derived from the Kaikki Hausa dictionary.

Builds a word-indexed lexicon from `data/kaikki-hausa.jsonl`, the curated
`data/overrides-ha.json` and marked headwords fetched from HausaDictionary.com
into `data/hausadictionary-ha.jsonl`. For each Kaikki entry we prefer the
phonemic IPA (/slashes/) since it carries tone and length unambiguously; we
fall back to the Wiktionary tone-marked canonical Boko form when IPA is
unavailable. The result is cached as `data/lexicon-ha.json`.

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
from hausadict import toned_boko
from ipa2harshe import ipa_to_harshe
from translit import to_harshe

ROOT = Path(__file__).resolve().parent.parent
KAIKKI = ROOT / "data" / "kaikki-hausa.jsonl"
OVERRIDES = ROOT / "data" / "overrides-ha.json"
HAUSADICT = ROOT / "data" / "hausadictionary-ha.jsonl"
CACHE = ROOT / "data" / "lexicon-ha.json"


def _strip_marks(word: str) -> str:
    """Case-fold and strip combining tone/length marks, keep base letters."""
    nfd = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in nfd if unicodedata.combining(c) == 0).strip()


def _harshe_key(harshe: str) -> str:
    """Ignore a leading glottal stop when comparing two spellings."""
    return harshe[1:] if harshe.startswith("\uea00") else harshe


def _with_initial_glottal(toned: str) -> str:
    """Harshe writes word-initial ʔ before vowels (SPEC §4.2)."""
    if toned and unicodedata.normalize("NFD", toned[0])[0] in "aeiou":
        return "'" + toned
    return toned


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
        toned = toned_boko(marked)
        harshe = to_harshe(_with_initial_glottal(toned) if toned else marked)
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


def hausadict_candidates(path: Path = HAUSADICT) -> list[dict]:
    """Turn marked HausaDictionary.com headwords into lexicon candidates.

    Only entries with a tone/length-marked headword can enter the pronunciation
    lexicon; unmarked dictionary headwords remain in the source JSONL for
    definitions and future review.
    """
    if not path.exists():
        return []
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        word = (row.get("word") or "").strip()
        if not word:
            continue
        stem = _strip_marks(word)
        fallback_gloss = (row.get("gloss") or "").strip()

        def add(marked: str, pos: str, gloss: str, target_stem: str | None = None,
                is_form: bool = False) -> None:
            marked = marked.strip()
            if not marked:
                return
            toned = toned_boko(marked)
            if not toned:
                return
            # Harshe writes a word-initial glottal stop before a vowel (SPEC
            # §4.2), although standard Boko leaves it unwritten.
            harshe = to_harshe(_with_initial_glottal(toned))
            if not harshe:
                return
            target = target_stem or stem
            key = (target, _harshe_key(harshe))
            if key in seen:
                return
            seen.add(key)
            out.append({
                "word": marked,
                "lemma": word,
                "stem": target,
                "harshe": harshe,
                "ipa": "",
                "pos": pos,
                "gloss": (gloss or fallback_gloss)[:200],
                "source": "hausadict",
                "unknown": [],
                "url": row.get("url", ""),
                "form": is_form,
            })

        for sense in row.get("senses") or []:
            definitions = sense.get("definitions") or []
            gloss = definitions[0] if definitions else fallback_gloss
            add(sense.get("marked") or "", sense.get("pos") or "", gloss)
        for marked in row.get("marked") or []:
            pos = (row.get("pos") or [""])[0]
            add(marked, pos, fallback_gloss)
        for form in row.get("forms") or []:
            form_stem = _strip_marks(form)
            if form_stem != stem:
                gloss = f"form of {word} — {fallback_gloss}" if fallback_gloss \
                    else f"form of {word}"
                add(form, "", gloss, form_stem, is_form=True)
            else:
                add(form, "", fallback_gloss, form_stem, is_form=True)
    return out


def hausadict_glosses(path: Path = HAUSADICT) -> dict[str, str]:
    """Collect fallback meanings for words HausaDictionary.com knows untoned."""
    if not path.exists():
        return {}
    glosses: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        word = (row.get("word") or "").strip()
        gloss = (row.get("gloss") or "").strip()
        if word and gloss:
            glosses.setdefault(_strip_marks(word), gloss[:200])
    return glosses


def build(path: Path = KAIKKI, overrides: Path = OVERRIDES,
          hausadict: Path = HAUSADICT) -> dict:
    """Scan Kaikki JSONL and emit a structured lexicon.

    The lexicon is indexed by base (tone-stripped) Boko form so a plain-Boko
    input sentence can be looked up. One base form may map to several
    candidates (homographs, tone contrasts, variant IPA); callers decide how
    to pick between them.

    Entries from `data/overrides-ha.json` are added first so they come out
    ahead of any Kaikki fallback for the same stem.  Marked headwords from
    `data/hausadictionary-ha.jsonl` add words the Kaikki dump does not cover.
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
    from_hausadict = hausadict_candidates(hausadict)
    base_stems = set(stems)
    hausadict_stems = set()
    hausadict_added = 0
    added_headword_stems = set()
    for cand in from_hausadict:
        if cand.get("form") and (cand["stem"] in base_stems
                                 or cand["stem"] in added_headword_stems):
            # Prose-mined forms are lowest priority: never make an existing
            # word ambiguous just because a marked token appeared elsewhere.
            continue
        known = {_harshe_key(c["harshe"]) for c in stems.get(cand["stem"], [])}
        if _harshe_key(cand["harshe"]) in known:
            continue
        stems.setdefault(cand["stem"], []).append(cand)
        hausadict_stems.add(cand["stem"])
        hausadict_added += 1
        if not cand.get("form"):
            added_headword_stems.add(cand["stem"])
    lex = {
        "meta": {
            "source": str(path.name),
            "overrides": str(overrides.name),
            "hausadict": str(hausadict.name),
            "entry_count": sum(len(v) for v in stems.values()),
            "stem_count": len(stems),
            "override_stems": len(override_stems),
            "hausadict_stems": len(hausadict_stems),
            "hausadict_entries": hausadict_added,
            "hausadict_candidates": len(from_hausadict),
            "skipped": skipped,
        },
        "stems": stems,
        "glosses": hausadict_glosses(hausadict),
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
        self.glosses: dict[str, str] = data.get("glosses", {})

    def meaning(self, boko_word: str) -> str:
        """Best available gloss, including untoned HausaDictionary entries."""
        candidate = self.best(boko_word)
        if candidate and candidate.get("gloss"):
            return candidate["gloss"]
        return self.glosses.get(_strip_marks(boko_word), "")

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

        Overrides are curated for Standard Kano Hausa and win over every
        imported source.  Within Kaikki, phonemic IPA beats the canonical Boko
        form; a marked HausaDictionary.com headword fills gaps the Kaikki dump
        leaves.
        """
        candidates = self.lookup(boko_word)
        if not candidates:
            return None
        order = {"override": 0, "ipa": 1, "canonical": 2, "hausadict": 3}
        candidates = sorted(candidates, key=lambda c: order.get(c.get("source"), 9))
        return candidates[0]

    def best_harshe(self, boko_word: str) -> tuple[str, str]:
        """Return (harshe_text, provenance tag).

        Provenance tags:
            dict-override  - from the curated overrides-ha.json file
            dict-ipa       - from Kaikki, Harshe derived from phonemic IPA
            dict-canonical - from Kaikki, Harshe derived from tone-marked Boko
            dict-hausadict - from HausaDictionary.com, marked headword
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
              f"({lex['meta']['skipped']} skipped; "
              f"{lex['meta'].get('hausadict_stems', 0)} stems from HausaDictionary)")
        return 0
    if len(argv) >= 2 and argv[1] == "--stats":
        lex = Lexicon.load_or_build()
        print("entries:", lex.meta.get("entry_count"))
        print("base forms:", lex.meta.get("stem_count"))
        print("homograph base forms:", sum(1 for _ in lex.homographs()))
        if "hausadict_stems" in lex.meta:
            print("HausaDictionary entries:", lex.meta.get("hausadict_entries"),
                  "across", lex.meta.get("hausadict_stems"), "base forms")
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
