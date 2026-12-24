"""Phoneme + tone coverage for Harshe Lab.

Pure-Python module: reads a prompt catalogue and the recorded-take state
produced by `tools/lab.py`, counts how often each Harshe segment and tone
appears in the catalogue (target), how often it appears across approved
and recorded takes, and summarises progress by dialect and speaker.

Returned as JSON for the browser dashboard; also importable from Python
tests. Nothing in here requires parselmouth, torch or the recording DB.
"""
from __future__ import annotations

from collections import Counter

from translit import CP_CONS, CP_SHORT, CP_LONG


TONE_NAMES = {"́": "H", "̀": "L", "̂": "F"}


def iter_phonemes(harshe_text):
    """Yield one segment label per PUA letter in a Harshe string.

    Consonants are labelled `C:<boko-name>`; vowels are `V:<v>` for short
    and `V:<v>ː` for long, so recording coverage distinguishes length.
    Tone marks and whitespace are ignored - tones are counted in
    `iter_tones` instead.
    """
    inv_cons = {v: k for k, v in CP_CONS.items()}
    inv_short = {v: k for k, v in CP_SHORT.items()}
    inv_long = {v: k for k, v in CP_LONG.items()}
    for ch in harshe_text:
        cp = ord(ch)
        if cp in inv_cons:
            yield "C:" + inv_cons[cp]
        elif cp in inv_short:
            yield "V:" + inv_short[cp]
        elif cp in inv_long:
            yield "V:" + inv_long[cp] + "ː"


def iter_tones(harshe_text):
    """Yield tone-mark labels: H, L, F."""
    for ch in harshe_text:
        if ch in TONE_NAMES:
            yield TONE_NAMES[ch]


def _rows(target: Counter, approved: Counter, takes: Counter):
    rows = []
    for label, count in target.most_common():
        rows.append({"label": label, "target": count,
                      "approved": approved.get(label, 0),
                      "takes": takes.get(label, 0)})
    return rows


def coverage(prompts: dict, state: dict) -> dict:
    """Compute dashboard rows for segments, tones, dialects, and speakers."""
    target_seg: Counter = Counter()
    target_tone: Counter = Counter()
    for p in prompts.values():
        for seg in iter_phonemes(p["text"]):
            target_seg[seg] += 1
        for tone in iter_tones(p["text"]):
            target_tone[tone] += 1

    approved_seg: Counter = Counter()
    approved_tone: Counter = Counter()
    take_seg: Counter = Counter()
    take_tone: Counter = Counter()
    dialects: dict[str, dict] = {}
    speakers: dict[str, dict] = {}

    approved_take_ids = {r["approved"] for r in state.get("reviews", {}).values()
                         if r.get("approved")}

    for take in state.get("takes", []):
        seconds = float(take.get("stats", {}).get("seconds", 0) or 0)
        dkey = take.get("dialect") or ""
        dialects.setdefault(dkey, {"takes": 0, "approved": 0, "seconds": 0.0})
        dialects[dkey]["takes"] += 1
        dialects[dkey]["seconds"] += seconds
        skey = take.get("speaker") or ""
        speakers.setdefault(skey, {"takes": 0, "approved": 0, "seconds": 0.0})
        speakers[skey]["takes"] += 1
        speakers[skey]["seconds"] += seconds
        prompt = prompts.get(take.get("prompt"))
        if not prompt:
            continue
        for seg in iter_phonemes(prompt["text"]):
            take_seg[seg] += 1
        for tone in iter_tones(prompt["text"]):
            take_tone[tone] += 1
        if take.get("id") in approved_take_ids:
            dialects[dkey]["approved"] += 1
            speakers[skey]["approved"] += 1
            for seg in iter_phonemes(prompt["text"]):
                approved_seg[seg] += 1
            for tone in iter_tones(prompt["text"]):
                approved_tone[tone] += 1

    totals = {
        "prompts": len(prompts),
        "approved": len(approved_take_ids),
        "takes": len(state.get("takes", [])),
        "seconds": round(sum(d["seconds"] for d in dialects.values()), 1),
    }
    return {
        "segments": _rows(target_seg, approved_seg, take_seg),
        "tones": _rows(target_tone, approved_tone, take_tone),
        "dialects": [{"name": k or "(unset)", **v} for k, v in
                     sorted(dialects.items(), key=lambda x: -x[1]["approved"])],
        "speakers": [{"name": k or "(unset)", **v} for k, v in
                     sorted(speakers.items(), key=lambda x: -x[1]["approved"])],
        "totals": totals,
    }
