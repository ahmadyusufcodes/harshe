"""Fetch and parse Hausa-English entries from HausaDictionary.com.

HausaDictionary.com is a MediaWiki-based Hausa-English dictionary.  Its Hausa
lemma pages carry English definitions, Hausa examples, plural forms and, on
many pages, a tone/length-marked Boko headword.  The site's own convention is
the classic dictionary one:

  * graves mark low tone (``à``);
  * circumflex marks falling tone (``â``, a long vowel);
  * macrons mark long vowels (``ā`` for long high, ``ā̀`` for long low);
  * vowels without a tone mark are high tone.

The tool crawls ``Category:Hausa_lemmas`` politely (``robots.txt`` asks for a
one-second crawl delay and the site asks for the ``botcheck=1`` consent
cookie), reads each page's raw wikitext (``?action=raw`` is small and allowed
by robots.txt) and writes one JSON object per lemma to
``data/hausadictionary-ha.jsonl``.  No raw wikitext is kept.  ``toned_boko``
turns a site headword into fully marked Boko so ``tools/lexicon.py`` can
merge the entries into the Harshe lexicon.

Typical use::

    python tools/hausadict.py --fetch
    python tools/hausadict.py --stats
    python tools/hausadict.py --lookup amfani ruwa
"""
from __future__ import annotations

import argparse
import html as htmllib
import http.client
import json
import re
import sys
import time
import unicodedata
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "hausadictionary-ha.jsonl"
BASE = "https://hausadictionary.com"
CATEGORY = BASE + "/Category:Hausa_lemmas"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36")
HEADERS = {"User-Agent": UA, "Cookie": "botcheck=1"}
DELAY = 1.0

POS_NAMES = {
    "noun", "verb", "adjective", "adverb", "interjection", "preposition",
    "pronoun", "conjunction", "numeral", "particle", "determiner",
    "proper noun", "phrase", "prefix", "suffix", "idiom", "proverb",
}
CATEGORY_POS = {
    "nouns": "noun", "verbs": "verb", "adjectives": "adjective",
    "adverbs": "adverb", "interjections": "interjection",
    "prepositions": "preposition", "pronouns": "pronoun",
    "conjunctions": "conjunction", "numerals": "numeral",
    "particles": "particle", "determiners": "determiner",
    "phrases": "phrase", "proverbs": "proverb", "idioms": "idiom",
}
SKIP_TOP = {
    "english", "sources", "pronunciation sources", "references",
    "see also", "external links", "notes", "usage notes",
}
SKIP_SUB = {
    "etymology", "sources", "pronunciation sources", "see also",
    "synonyms", "antonyms", "related terms", "descendants", "anagrams",
    "translations", "usage notes", "notes", "kalmomin dake kamar wannan",
    "references", "further reading", "alternative forms", "alternative form",
    "variants",
}
TONE_MARKS = {"\u0300": "L", "\u0301": "H", "\u0302": "F", "\u0303": "F"}
LENGTH_MARKS = {"\u0304", "\u02d0"}
VOWELS = set("aeiou")
HEADING_RE = re.compile(r"^(={2,6})\s*(.*?)\s*\1\s*$")
DEFINITION_RE = re.compile(r"^#(?![#:])\s*(.+)$")
EXAMPLE_RE = re.compile(r"^(?:#:|##+)\s*(.+)$")
CATEGORY_RE = re.compile(r"(?<!\[\[:)\[\[Category:([^\]|]+)\]\]")


# --------------------------------------------------------------------- text helpers
def clean(text: str) -> str:
    text = unicodedata.normalize("NFC", htmllib.unescape(text))
    text = text.replace("\u200e", "").replace("\u200f", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", text).strip()


TEMPLATE_RE = re.compile(r"\{\{([^{}]*)\}\}")


def _template_replacement(match: re.Match) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name = parts[0].lower()
    args = [p for p in parts[1:] if p and "=" not in p]
    if name == "plural of" and args:
        return f"plural of {args[0]}"
    if name in ("feminine of", "masculine of") and args:
        return f"{name} {args[0]}"
    if name in ("syn", "synonyms") and args:
        return "Synonyms: " + ", ".join(args)
    return ""


def _strip_templates(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = TEMPLATE_RE.sub(_template_replacement, text)
    return text


def _strip_all_templates(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = TEMPLATE_RE.sub("", text)
    return text


def wiki_to_text(text: str) -> str:
    """Flatten wiki markup (links, templates, tags, quotes) to plain text."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<html>.*?</html>", "", text, flags=re.S | re.I)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.S | re.I)
    text = re.sub(r"<ref[^>]*/>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = _strip_templates(text)
    text = CATEGORY_RE.sub("", text)
    text = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[Category:[^\]|]+\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[:?Category:[^\]|]*\|([^\]]*)\]\]", r"\1", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[(?:https?:)?//[^\s\]]+(?:\s+([^\]]+))?\]",
                  lambda m: m.group(1) or "", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"'''''|'''|''", "", text)
    return clean(text)


def _norm_title(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u02bc", "'").replace("`", "'")
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"[\s_-]+", " ", text).strip()


def _has_diacritics(text: str) -> bool:
    nfd = unicodedata.normalize("NFD", text)
    return any(mark in nfd for mark in list(TONE_MARKS) + list(LENGTH_MARKS))


FORM_TOKEN_RE = re.compile(r"[^\s.,;:!?()\[\]{}\"<>|=]+", re.UNICODE)
VALID_FORM_CHARS = set("aeiouɓɗƙƴɽbcdfghjklmnpqrstwxyz'’ʼ-")


def extract_toned_forms(text: str) -> list[str]:
    """Find tone/length-marked Hausa words anywhere in a page's prose.

    The site's examples and pronunciation notes often spell inflected and
    plural forms with the same grave/acute/circumflex/macron notation as
    headwords (e.g. ``àbūbuwā̀``, ``muhūrin``, ``gwamnōnī``).  Forms using
    other diacritics (Quran tilde notation, foreign names, ``r̃``) are left
    alone.
    """
    out: list[str] = []
    seen: set[str] = set()
    for raw_token in FORM_TOKEN_RE.findall(text):
        token = raw_token.strip("'’ʼ-–—")
        if not token:
            continue
        nfc = unicodedata.normalize("NFC", token)
        nfd = unicodedata.normalize("NFD", nfc)
        if not any(mark in nfd for mark in ("\u0300", "\u0301", "\u0302", "\u0304")):
            continue
        if "\u0303" in nfd:
            continue
        ok = True
        for char in nfd:
            if unicodedata.combining(char):
                if char not in ("\u0300", "\u0301", "\u0302", "\u0304"):
                    ok = False
                    break
            elif char.lower() not in VALID_FORM_CHARS:
                ok = False
                break
        if not ok or not any(c in "aeiou" for c in nfd.lower()
                             if not unicodedata.combining(c)):
            continue
        if toned_boko(nfc) is None:
            continue
        if nfc not in seen:
            seen.add(nfc)
            out.append(nfc)
    return out


# --------------------------------------------------------------------- fetching
def page_url(title: str) -> str:
    return BASE + "/" + urllib.parse.quote(title.replace(" ", "_"))


_connection: http.client.HTTPSConnection | None = None


def fetch_url(url: str, tries: int = 3) -> str:
    """GET a URL over a reused keep-alive connection."""
    global _connection
    parsed = urllib.parse.urlsplit(url)
    path = parsed.path + ("?" + parsed.query if parsed.query else "")
    last: Exception | None = None
    for attempt in range(tries):
        try:
            if _connection is None:
                _connection = http.client.HTTPSConnection(parsed.netloc, timeout=30)
            _connection.request("GET", path, headers=HEADERS)
            response = _connection.getresponse()
            body = response.read().decode("utf-8")
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status} for {url}")
            return body
        except Exception as exc:  # reconnect on keep-alive or network failure
            last = exc
            try:
                if _connection:
                    _connection.close()
            finally:
                _connection = None
            if attempt + 1 < tries:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Could not fetch {url}: {last}")


def fetch_raw(title: str) -> str:
    """Fetch the raw wikitext of one page (one request)."""
    return fetch_url(page_url(title) + "?action=raw")


def fetch_titles(delay: float = DELAY) -> list[str]:
    """Crawl Category:Hausa_lemmas and return page titles in wiki order."""
    titles: list[str] = []
    seen: set[str] = set()
    pagefrom: str | None = None
    started = 0.0
    while True:
        url = CATEGORY
        if pagefrom:
            url += "?" + urllib.parse.urlencode({"pagefrom": pagefrom})
        wait = delay - (time.monotonic() - started)
        if wait > 0:
            time.sleep(wait)
        started = time.monotonic()
        body = fetch_url(url)
        match = re.search(r'<div id="mw-pages"[^>]*>(.*?)<div class="printfooter"',
                          body, re.S)
        segment = match.group(1) if match else body
        found = re.findall(r'<a href="/([^"#?]+)"[^>]*title="([^"]+)"', segment)
        added = 0
        for _, raw_title in found:
            title = clean(htmllib.unescape(raw_title))
            if not title or ":" in title or title in seen:
                continue
            seen.add(title)
            titles.append(title)
            added += 1
        next_page = re.search(
            r'href="/w/index\.php\?title=Category:Hausa_lemmas&amp;pagefrom=([^"#]+)',
            body)
        if not next_page or not added:
            break
        pagefrom = htmllib.unescape(urllib.parse.unquote(next_page.group(1)))
    return titles


# --------------------------------------------------------------------- parsing
def _heading_pos(text: str) -> str | None:
    text = re.sub(r"\s*\d+$", "", text.strip())
    text = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip().lower()
    return text if text in POS_NAMES else None


def _split_definition(text: str) -> str:
    parts = [clean(p) for p in text.split("<>") if clean(p)]
    return " = ".join(parts) if len(parts) == 2 else (parts[0] if parts else "")


def _headword_candidate(line: str, title: str) -> str | None:
    """Return the marked headword at the start of a plain list-free line."""
    text = _strip_all_templates(line)
    text = CATEGORY_RE.sub("", text)
    text = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"'''''|'''|''", "", text)
    text = clean(htmllib.unescape(text))
    if not text:
        return None
    # Drop trailing gender annotation and plural parentheticals.
    candidate = re.split(r"\s+(?:m|f|mf|pl)\b", text, maxsplit=1)[0]
    candidate = re.sub(r"\s*\(plural.*$", "", candidate).strip()
    candidate = candidate.strip("()[]{} \t")
    if not candidate or not _has_diacritics(candidate):
        return None
    if _norm_title(candidate) != _norm_title(title):
        return None
    return candidate


def parse_wikitext(title: str, raw: str) -> dict | None:
    """Parse raw HausaDictionary wikitext into a JSON-ready record."""
    stripped = raw.lstrip("\ufeff \n\t")
    if stripped.upper().startswith("#REDIRECT"):
        return None

    categories = []
    for match in CATEGORY_RE.finditer(raw):
        cat = clean(match.group(1).replace("_", " "))
        if cat not in categories:
            categories.append(cat)

    senses: list[dict] = []
    marked_forms: list[str] = []
    state = {
        "top": "", "sub": "", "pos": "", "marked": "", "marked_seen": False,
        "definitions": [], "plain": [], "examples": [], "skip": False,
        "sense_open": False, "plain_ok": True,
    }

    def flush():
        definitions = state["definitions"] or state["plain"]
        if definitions:
            sense = {
                "pos": state["pos"],
                "marked": state["marked"],
                "definitions": definitions[:8],
            }
            if state["examples"]:
                sense["examples"] = state["examples"][:4]
            senses.append(sense)
            if state["marked"] and state["marked"] not in marked_forms:
                marked_forms.append(state["marked"])
        elif state["marked"] and state["marked"] not in marked_forms:
            marked_forms.append(state["marked"])
        state.update(marked="", marked_seen=False, definitions=[], plain=[],
                     examples=[], sense_open=False, plain_ok=True)

    for raw_line in raw.splitlines():
        line = raw_line.rstrip()
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            text = wiki_to_text(heading.group(2))
            lower = text.strip().lower()
            flush()
            if level == 2:
                state["top"] = lower
                state["sub"] = ""
                state["skip"] = (
                    lower in SKIP_TOP
                    or lower.startswith("google translation")
                    or lower.startswith("category:")
                    or lower.split(" ", 1)[0].rstrip(":") in ("sources", "references"))
            else:
                state["sub"] = lower
                top_skip = (state["top"] in SKIP_TOP
                            or state["top"].startswith("google translation")
                            or state["top"].startswith("category:"))
                state["skip"] = (
                    top_skip
                    or lower.startswith("google translation")
                    or lower in SKIP_SUB)
            state["pos"] = "" if state["skip"] else (_heading_pos(text) or "")
            state["plain_ok"] = (not state["skip"]
                                 and lower not in ("pronunciation", "etymology"))
            continue
        if state["skip"]:
            continue

        match = EXAMPLE_RE.match(line)
        if match and state["sense_open"]:
            text = _split_definition(wiki_to_text(match.group(1)))
            if text and text not in state["examples"] and len(state["examples"]) < 4:
                state["examples"].append(text[:400])
            continue

        match = DEFINITION_RE.match(line)
        if match:
            state["sense_open"] = True
            state["marked_seen"] = True
            text = _split_definition(wiki_to_text(match.group(1)))
            if text and text not in state["definitions"]:
                state["definitions"].append(text)
            continue

        if not line.strip() or line.lstrip().startswith(("#", "*", ":", ";", "|", "!")):
            continue

        # Plain lines before the first definition in a section may be the
        # tone-marked headword (e.g. "àbinci m", "lī̀mâm m (plural ...)").
        if not state["marked_seen"] and not state["definitions"]:
            candidate = _headword_candidate(line, title)
            if candidate:
                state["marked"] = candidate
                state["marked_seen"] = True
                continue
        # Some imported pages only carry a bare translation line (no "#").
        if not state["plain_ok"]:
            continue
        if line.lstrip().startswith(("{{", "{|")):
            continue
        text = _split_definition(wiki_to_text(line))
        if not text or text.lower().startswith(("see also", "synonyms:", "antonyms:")):
            continue
        if re.match(r'(?i)^(?:src|href|type|style|class|width|height|controls|preload|resource|data-)=', text):
            continue
        if "://" in text:
            continue
        if text not in state["plain"]:
            state["plain"].append(text)

    flush()

    if not senses and not marked_forms:
        return None

    pos_list: list[str] = []
    for sense in senses:
        if sense["pos"] and sense["pos"] not in pos_list:
            pos_list.append(sense["pos"])
    if not pos_list:
        for category in categories:
            cat = CATEGORY_POS.get(category.lower(), category.lower())
            if cat in POS_NAMES and cat not in pos_list:
                pos_list.append(cat)

    glosses: list[str] = []
    for sense in senses:
        for definition in sense["definitions"]:
            if definition not in glosses:
                glosses.append(definition)
    forms = [form for form in extract_toned_forms(wiki_to_text(raw))
             if form not in marked_forms][:40]
    entry = {
        "word": clean(title),
        "url": page_url(title),
        "marked": marked_forms,
        "forms": forms,
        "pos": pos_list,
        "gloss": glosses[0] if glosses else "",
        "glosses": glosses[:8],
        "senses": senses,
        "categories": categories,
    }
    return entry


# --------------------------------------------------------------------- tone conversion
def toned_boko(marked: str) -> str | None:
    """Convert HausaDictionary tone/length notation into fully toned Boko.

    Unmarked vowels are high tone on the site, so they get an acute accent in
    the output.  Graves stay low, circumflex/tilde become falling, macrons (or
    doubled vowels) become length, and the trill ``r̃`` is preserved.  Returns
    None when the input contains unsupported marks.
    """
    if not marked:
        return None
    nfd = unicodedata.normalize("NFD", marked.strip().lower())
    out: list[str] = []
    i = 0
    saw_vowel = False
    while i < len(nfd):
        ch = nfd[i]
        i += 1
        if unicodedata.combining(ch):
            return None
        marks = set()
        while i < len(nfd) and (unicodedata.combining(nfd[i]) or nfd[i] == "\u02d0"):
            marks.add(nfd[i])
            i += 1
        if ch in VOWELS:
            saw_vowel = True
            tone = "H"
            for mark, name in TONE_MARKS.items():
                if mark in marks:
                    tone = name
            long = bool(marks & LENGTH_MARKS)
            if i < len(nfd) and nfd[i] == ch:
                long = True
                i += 1
            accent = {"L": "\u0300", "H": "\u0301", "F": "\u0302"}[tone]
            # Diphthongs ai/au carry one tone on the first vowel; the second
            # element stays unmarked (SPEC §4.1).
            if ch == "a" and i < len(nfd) and nfd[i] in "iu":
                second = nfd[i]
                nxt = nfd[i + 1] if i + 1 < len(nfd) else ""
                if not nxt or (not unicodedata.combining(nxt)
                               and nxt not in VOWELS and nxt != "\u02d0"):
                    i += 1
                    if long:
                        out.extend([ch, accent, ch, second])
                    else:
                        out.extend([ch, accent, second])
                    continue
            if long:
                out.extend([ch, accent, ch])
            else:
                out.extend([ch, accent])
            continue
        if ch.isspace() or ch in "'’ʼ-–—":
            out.append(ch)
            continue
        if ch == "r" and "\u0303" in marks:
            out.extend(["r", "\u0303"])
            continue
        if ch in "ɓɗƙƴɽbcdfghjklmnpqrstwxyzʔ":
            out.append(ch)
            continue
        return None
    if not saw_vowel:
        return None
    return unicodedata.normalize("NFC", "".join(out))


# --------------------------------------------------------------------- record store
def load(path: Path = DATA) -> dict[str, dict]:
    entries: dict[str, dict] = {}
    if not path.exists():
        return entries
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            entries[row["word"]] = row
    return entries


CACHE = ROOT / ".hausadict-cache"


def _cache_file(cache_dir: Path, title: str) -> Path:
    return cache_dir / (urllib.parse.quote(title, safe="") + ".wiki")


def fetch_all(out: Path = DATA, delay: float = DELAY, limit: int | None = None,
              titles_path: Path | None = None, titles_list: list[str] | None = None,
              cache_dir: Path | None = CACHE) -> int:
    if titles_list is not None:
        titles = titles_list
    elif titles_path and titles_path.exists():
        titles = json.loads(titles_path.read_text(encoding="utf-8"))
    else:
        titles = fetch_titles(delay)
    existing = load(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    started = 0.0
    with out.open("a", encoding="utf-8") as handle:
        for title in titles:
            if title in existing:
                continue
            if limit is not None and count >= limit:
                break
            cached = _cache_file(cache_dir, title) if cache_dir else None
            raw = None
            if cached and cached.exists():
                raw = cached.read_text(encoding="utf-8")
            else:
                wait = delay - (time.monotonic() - started)
                if wait > 0:
                    time.sleep(wait)
                started = time.monotonic()
                try:
                    raw = fetch_raw(title)
                    if cached:
                        cached.write_text(raw, encoding="utf-8")
                except Exception as exc:  # keep going on a single bad page
                    print(f"skip {title}: {exc}", file=sys.stderr, flush=True)
                    continue
            try:
                entry = parse_wikitext(title, raw)
            except Exception as exc:
                print(f"parse error {title}: {exc}", file=sys.stderr, flush=True)
                entry = None
            if entry:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
                handle.flush()
                count += 1
                if count % 50 == 0:
                    print(f"{count} new entries ({title})", file=sys.stderr, flush=True)
            else:
                print(f"no entry: {title}", file=sys.stderr, flush=True)
    return count


def reparse(out: Path = DATA, cache_dir: Path = CACHE) -> int:
    """Rebuild the JSONL from cached raw wikitext without touching the network."""
    if not cache_dir.exists():
        return 0
    rows = []
    for path in sorted(cache_dir.glob("*.wiki")):
        title = urllib.parse.unquote(path.stem)
        raw = path.read_text(encoding="utf-8")
        try:
            entry = parse_wikitext(title, raw)
        except Exception as exc:
            print(f"parse error {title}: {exc}", file=sys.stderr, flush=True)
            continue
        if entry:
            rows.append(entry)
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(out.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    temp.replace(out)
    return len(rows)


# --------------------------------------------------------------------- CLI
def _cli(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--fetch", action="store_true",
                        help="Fetch Hausa lemma pages and write JSONL")
    parser.add_argument("--reparse", action="store_true",
                        help="Rebuild the JSONL from .hausadict-cache offline")
    parser.add_argument("--out", type=Path, default=DATA)
    parser.add_argument("--titles", type=Path,
                        help="Use a cached titles JSON list instead of re-crawling")
    parser.add_argument("--cache", type=Path, default=CACHE,
                        help="Directory for raw wikitext cache (default .hausadict-cache)")
    parser.add_argument("--limit", type=int, help="Fetch at most N new pages")
    parser.add_argument("--delay", type=float, default=DELAY)
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--lookup", nargs="+", help="Look up headwords")
    args = parser.parse_args(argv[1:])

    if args.fetch:
        added = fetch_all(args.out, args.delay, args.limit, args.titles,
                          cache_dir=args.cache)
        print(f"wrote {added} new entries to {args.out}")
        return 0
    if args.reparse:
        total = reparse(args.out, args.cache)
        print(f"wrote {total} entries to {args.out}")
        return 0
    entries = load(args.out)
    if args.lookup:
        for word in args.lookup:
            row = entries.get(word) or entries.get(clean(word))
            if not row:
                print(f"{word}: not found")
                continue
            print(f"{word}: marked={row.get('marked')} pos={row.get('pos')}")
            print(f"  gloss: {row.get('gloss')}")
            for sense in row.get("senses", []):
                print(f"  [{sense.get('pos') or '-'}] {sense.get('marked') or ''} "
                      f"{sense.get('definitions')}")
        return 0
    if args.stats or not argv[1:]:
        marked = [e for e in entries.values() if e.get("marked")]
        toned = []
        for entry in marked:
            for form in entry["marked"]:
                if toned_boko(form):
                    toned.append((entry["word"], form))
        print(f"entries: {len(entries)}")
        print(f"with marked headword: {len(marked)} ({len(toned)} forms convertible)")
        print(f"with POS: {sum(1 for e in entries.values() if e.get('pos'))}")
        print(f"with gloss: {sum(1 for e in entries.values() if e.get('gloss'))}")
        if marked[:5]:
            print("samples:")
            for entry in marked[:5]:
                print(f"  {entry['word']}: {entry['marked']} -> "
                      f"{[toned_boko(m) for m in entry['marked']]}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
