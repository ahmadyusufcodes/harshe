"""The demo's JavaScript transliterator must agree with tools/translit.py.

Skipped when node is not installed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import translit  # noqa: E402

NODE = shutil.which("node")
JS = ROOT / "docs" / "harshe.js"
KAIKKI = ROOT / "data" / "kaikki-hausa.jsonl"


def headwords():
    if not KAIKKI.exists():
        pytest.skip("kaikki data not downloaded")
    words = set()
    for line in open(KAIKKI, encoding="utf-8"):
        e = json.loads(line)
        for form in e.get("forms", []):
            if "canonical" in form.get("tags", []):
                head = form["form"]
                if not any(c in head for c in "()[]/,;"):
                    words.add(head)
    return sorted(words)


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_matches_python():
    words = headwords()
    script = f"""
const {{toHarshe}} = require({json.dumps(str(JS))});
const words = {json.dumps(words)};
const out = words.map(w => toHarshe(w));
process.stdout.write(JSON.stringify(out));
"""
    res = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True)
    js_out = json.loads(res.stdout)
    for word, js in zip(words, js_out):
        py = translit.to_harshe(word)
        assert js == py, f"{word!r}: js={[hex(ord(c)) for c in js]} py={[hex(ord(c)) for c in py]}"
