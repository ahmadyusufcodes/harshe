"""Local prompt catalogue, recording archive and reviewed training export."""
import hashlib
import io
import json
import re
import sqlite3
import unicodedata
import wave
import zipfile
from pathlib import Path

import numpy as np
import parselmouth as pm

from coverage import coverage as _compute_coverage
from hausadict import load as load_hausadict
from ipa2harshe import ipa_to_harshe
from lexicon import hausadict_candidates, _strip_marks
from translit import CONSONANTS, CP_CONS, SHORT_VOWELS, to_harshe, from_harshe
from voice import ROOT, decode

SENTENCES_FILE = ROOT / "data" / "sentences-ha.jsonl"


def catalogue():
    prompts = {}

    def add(kind, text, label="", gloss="", ipa="", source=None):
        key = hashlib.sha256(json.dumps([kind, label, gloss, ipa, text, source]).encode()).hexdigest()[:24]
        prompts[key] = dict(id=key, kind=kind, text=text, label=label or from_harshe(text),
                            gloss=gloss, ipa=ipa)

    for word, gloss in [("sànnú", "Hello"), ("háusá", "Hausa"), ("bàabá", "Father"),
                        ("báabà", "Paternal aunt"), ("báabáa", "Indigo"),
                        ("mùtûm", "Person"), ("gáskíyáa", "Truth")]:
        add("Starter", to_harshe(word), gloss=gloss)
    for v in SHORT_VOWELS:
        for suffix in ["́", "̀", "́"+v, "̀"+v, "̂"+v, "̂n"]:
            add("Sounds", to_harshe(v+suffix), gloss="Vowel drill")
    for c in CONSONANTS:
        letter = chr(CP_CONS[c])
        add("Sounds", letter, gloss="Isolated consonant · microphone only")
        for v in SHORT_VOWELS:
            add("Syllables", letter+to_harshe(v+"́"), gloss="Practice combination · skip if unnatural")
    for sentence in [
        "Ina kwana?", "Lafiya lau.", "Sannu da aiki.", "Yau zan je kasuwa.",
        "Gaskiya ta fi kwabo.", "Me kake yi?", "Ki kawo mini ruwa.",
        "An yi ruwa jiya.", "Na sayi littattafai uku.", "Allah ya ba mu lafiya.",
        "Wata rana, wani yaro ya ga tsuntsu a kan bishiya.",
        "Ya zuba ruwa a cikin ƙoƙo.", "Tsuntsun ya sha ruwan, ya tashi.",
    ]:
        add("Sentences", to_harshe(sentence), sentence, "Draft · supply tone and length")
    if SENTENCES_FILE.exists():
        # Curated corpus produced by tools/make_sentences.py.  Each row is a
        # full sentence already retranscribed through boko2harshe, with a
        # confidence score the reviewer can see in the label line.
        for line in SENTENCES_FILE.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            gloss = f"Corpus · confidence {row.get('confidence', 0):.2f}"
            add("Corpus", row["harshe"], row["boko"], gloss, source=row.get("source"))
    kaikki_stems = set()
    kaikki_toned = set()
    for index,line in enumerate((ROOT/"data/kaikki-hausa.jsonl").read_text().splitlines()):
        row = json.loads(line)
        kaikki_stems.add(_strip_marks(row["word"]))
        gloss = next((g for sense in row["senses"] for g in sense.get("glosses", [])), "")
        variants = [s["ipa"] for s in row.get("sounds", []) if s.get("ipa","").startswith("/")]
        canonical = next((f.get("form", "") for f in row.get("forms", [])
                          if "canonical" in (f.get("tags") or [])), "")
        if variants or any(ch in unicodedata.normalize("NFD", canonical)
                           for ch in "\u0300\u0301\u0302\u0303\u0304\u02d0"):
            kaikki_toned.add(_strip_marks(row["word"]))
        for variant,ipa in enumerate(variants or [""]):
            text = ipa_to_harshe(ipa)[0] if ipa else to_harshe(row["word"])
            add("Dictionary", text, row["word"], gloss, ipa, [index,variant])
    # HausaDictionary.com words the Kaikki dump does not cover: marked
    # headwords become fully toned prompts, unmarked ones become editable
    # drafts (like the 47 Kaikki records without phonemic IPA).
    override_stems = {
        _strip_marks(entry.get("boko", entry.get("marked", "")))
        for entry in json.loads((ROOT/"data/overrides-ha.json").read_text())
        .get("entries", [])
    }
    hd_by_stem = {}
    for cand in hausadict_candidates():
        hd_by_stem.setdefault(cand["stem"], []).append(cand)
    seen_prompts = set()
    for index, row in enumerate(load_hausadict().values()):
        stem = _strip_marks(row.get("word", ""))
        if not stem or stem in override_stems:
            continue
        marked = hd_by_stem.get(stem, [])
        if stem in kaikki_toned:
            continue
        if not marked and stem in kaikki_stems:
            continue
        if marked:
            for ci, cand in enumerate(marked):
                key = (stem, cand["harshe"])
                if key in seen_prompts:
                    continue
                seen_prompts.add(key)
                add("HausaDict", cand["harshe"], row["word"],
                    cand["gloss"][:140], "", ["hausadict", index, ci])
            continue
        gloss = (row.get("gloss") or "").strip()
        if not gloss:
            continue
        key = (stem, "")
        if key in seen_prompts:
            continue
        seen_prompts.add(key)
        text = to_harshe(row["word"])
        if text:
            add("HausaDict", text, row["word"],
                gloss[:110] + " · source has no tone marks", "",
                ["hausadict", index])
    return prompts


def spectrum(raw):
    with wave.open(io.BytesIO(raw)) as wav:
        rate = wav.getframerate()
        x = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")/32768
    size = int(rate*.025)
    frames = np.lib.stride_tricks.sliding_window_view(x, size)
    windows = frames[np.linspace(0,len(frames)-1,500).astype(int)]
    power = np.abs(np.fft.rfft(windows*np.hanning(size)))[:,:125]/size
    return np.clip((20*np.log10(power+1e-8)+85)*4,0,255).astype("uint8").tobytes()


def analyze(raw):
    with wave.open(io.BytesIO(raw)) as wav:
        rate, n = wav.getframerate(), wav.getnframes()
        if (wav.getnchannels(), wav.getsampwidth()) != (1, 2) or not (
                16000 <= rate <= 96000 and .15 <= n/rate <= 61):
            raise ValueError("Use a mono PCM16 WAV, 0.15–60 seconds, 16–96 kHz.")
        x = np.frombuffer(wav.readframes(n), "<i2").astype(float)/32768
    if len(x) != n:
        raise ValueError("Incomplete WAV")
    level = 20*np.log10(max(1e-8, np.std(x)))
    warnings = []
    if level < -40:
        warnings.append("Very quiet")
    if abs(x).max() >= .999:
        warnings.append("Possible clipping")
    sound = pm.Sound(x, rate)
    pitch = sound.to_pitch(time_step=.01, pitch_floor=65, pitch_ceiling=450)
    f = pitch.selected_array["frequency"]
    voiced = f[f>0]
    formants = sound.to_formant_burg(time_step=.02)
    def formant(i):
        values = [formants.get_value_at_time(i, t) for t in pitch.xs()[f>0][::3]]
        valid = [v for v in values if np.isfinite(v)]
        return round(np.median(valid)) if valid else None
    frames = x[:len(x)//(rate//100)*(rate//100)].reshape(-1, rate//100)
    silence = (np.std(frames, axis=1) < .006).mean()
    return dict(seconds=round(n/rate, 3), rate=rate, level=round(level, 1),
                warnings=warnings, silence=round(100*silence),
                hz=round(np.median(voiced)) if voiced.size else None,
                f1=formant(1), f2=formant(2),
                pitch=np.rint(f).astype(int).tolist(), start=pitch.x1)


def validate(text):
    if not isinstance(text, str) or not 0 < len(text) <= 240:
        raise ValueError("Use 1–240 characters.")
    if len(text)==1 and ord(text) in CP_CONS.values():
        return
    for part in re.split(r"[.,!?;:\n–—-]+", text):
        if part.strip():
            _, spans = decode(part)
            if any(not s[2] for s in spans):
                raise ValueError("Mark every vowel nucleus before approval.")
    if not re.search("[\uea40-\uea49]", text):
        raise ValueError("Missing vowels")


class Lab:
    def __init__(self, directory):
        folder = Path(directory)
        folder.mkdir(mode=0o700, exist_ok=True, parents=True)
        self.db = sqlite3.connect(folder/"lab.sqlite3")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS reviews(id TEXT PRIMARY KEY, data TEXT);
          CREATE TABLE IF NOT EXISTS takes(id INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt TEXT, speaker TEXT, dialect TEXT, stats TEXT, audio BLOB,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS attempts(prompt TEXT, expected TEXT, answer TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
          CREATE TABLE IF NOT EXISTS custom(id TEXT PRIMARY KEY, text TEXT);
        """)
        self.prompts = catalogue()
        for key, text in self.db.execute("SELECT * FROM custom"):
            self.custom(text)

    def custom(self, text):
        if not isinstance(text, str) or not 0 < len(text.strip()) <= 240:
            raise ValueError("Enter a prompt up to 240 characters.")
        key = "own"+hashlib.sha256(text.encode()).hexdigest()[:24]
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO custom VALUES(?,?)", (key,text))
        self.prompts[key] = dict(id=key, text=text, label=from_harshe(text),
                                 kind="Custom", gloss="", ipa="")
        return self.prompts[key]

    def take(self, key, speaker, dialect, raw):
        if key not in self.prompts or not speaker.strip() or not dialect.strip():
            raise ValueError("Set a speaker alias and dialect.")
        stats = analyze(raw)
        with self.db:
            cur = self.db.execute("""INSERT INTO takes(prompt,speaker,dialect,stats,audio)
              VALUES(?,?,?,?,?)""", (key,speaker[:80],dialect[:80],json.dumps(stats),raw))
        return cur.lastrowid

    def state(self):
        reviews = {k:json.loads(v) for k,v in self.db.execute("SELECT * FROM reviews")}
        takes = [dict(t, stats=json.loads(t["stats"])) for t in self.db.execute(
            "SELECT id,prompt,speaker,dialect,stats,created FROM takes ORDER BY id DESC")]
        total, correct = self.db.execute("SELECT count(*),sum(expected=answer) FROM attempts").fetchone()
        return dict(reviews=reviews,takes=takes,attempts=total,correct=correct or 0)

    def coverage(self):
        """Phoneme, tone, dialect, and speaker coverage for the dashboard."""
        return _compute_coverage(self.prompts, self.state())

    def recorded(self, text, speaker, dialect):
        """Prefer a complete approved utterance, else join exact word recordings."""
        if not 0 < len(text) <= 240:
            raise ValueError("Enter up to 240 characters.")
        refs = {}
        for row in self.db.execute("""SELECT t.id, r.data FROM reviews r JOIN takes t
                ON r.id=t.prompt WHERE t.speaker=? AND t.dialect=? ORDER BY t.id""",
                (speaker, dialect)):
            r = json.loads(row["data"])
            if r["approved"] == row["id"] and not r["holdout"]:
                refs[r["text"]] = row["id"]

        def fetch(key):
            return self.db.execute("SELECT audio FROM takes WHERE id=?", (refs[key],)).fetchone()[0]

        text = text.strip()
        if text in refs:
            return fetch(text)
        parts = re.findall(r"[\uea00-\uea1f\uea40-\uea49\u0300-\u0302]+|.",text,re.S)
        punctuation = " .,;:!?\n–—-"
        missing = {from_harshe(p) for p in parts if p not in punctuation and p not in refs}
        if missing:
            raise ValueError("Record and approve these exact readings first: "+", ".join(sorted(missing)))
        if not any(p in refs for p in parts):
            raise ValueError("Enter at least one word.")
        rate = 24000
        out = io.BytesIO()
        with wave.open(out,"wb") as wav:
            wav.setparams((1,2,rate,0,"NONE",""))
            for p in parts:
                if p in punctuation:
                    wav.writeframes(bytes(2*int(rate*(.04 if p==" " else .25))))
                    continue
                with wave.open(io.BytesIO(fetch(p))) as src:
                    x = np.frombuffer(src.readframes(src.getnframes()),"<i2").astype(float)
                    sr = src.getframerate()
                # Retain 80 ms of context around the first and last audible samples.
                active = np.flatnonzero(abs(x)>max(100,.015*abs(x).max()))
                if active.size:
                    x = x[max(0,active[0]-int(.08*sr)):active[-1]+int(.08*sr)]
                if wav.getnframes()/rate+len(x)/sr>90:
                    raise ValueError("Split this recording into shorter sentences.")
                y = pm.Sound(x,sr).resample(rate).values[0]
                wav.writeframes(np.clip(y,-32768,32767).astype("<i2").tobytes())
        return out.getvalue()

    def action(self, body):
        if body["op"] == "custom":
            return self.custom(body["text"])
        key = body["id"]
        if key not in self.prompts:
            raise ValueError("Unknown prompt")
        with self.db:
            if body["op"] == "delete":
                row = self.db.execute("SELECT data FROM reviews WHERE id=?", (key,)).fetchone()
                if row and json.loads(row[0])["approved"] == int(body["take"]):
                    raise ValueError("Remove approval before deleting this take.")
                self.db.execute("DELETE FROM takes WHERE prompt=? AND id=?", (key,int(body["take"])))
                return True
            if body["op"] == "listen":
                row = self.db.execute("SELECT data FROM reviews WHERE id=?", (key,)).fetchone()
                expected = json.loads(row[0])["text"] if row else self.prompts[key]["text"]
                self.db.execute("INSERT INTO attempts(prompt,expected,answer) VALUES(?,?,?)",
                                (key, expected, body["answer"]))
                return {"expected":expected}
            if body["op"] != "review":
                raise ValueError("Unknown action")
            data = {k:body[k] for k in ("text","rating","issues","notes","approved","holdout")}
            if data["approved"]:
                validate(data["text"])
                take = self.db.execute("SELECT stats FROM takes WHERE prompt=? AND id=?",
                                       (key,data["approved"])).fetchone()
                if not take or json.loads(take[0])["level"] < -60:
                    raise ValueError("Choose an audible take from this prompt.")
            self.db.execute("INSERT OR REPLACE INTO reviews VALUES(?,?)", (key,json.dumps(data)))
        return data

    def export(self, output):
        state = self.state()
        held = {r["text"] for r in state["reviews"].values() if r["holdout"]}
        manifests = {"train":[], "test":[]}
        with zipfile.ZipFile(output, "w") as archive:
            for t in state["takes"]:
                key = t["prompt"]
                r = state["reviews"].get(key)
                if not r or r["approved"] != t["id"]:
                    continue
                name = f"wav/{t['id']}.wav"
                audio = self.db.execute("SELECT audio FROM takes WHERE id=?", (t["id"],)).fetchone()[0]
                archive.writestr(name, audio)
                split = "test" if r["text"] in held else "train"
                manifests[split].append(json.dumps(dict(t, file=name, harshe=r["text"],
                    boko=from_harshe(r["text"]), source=self.prompts[key]), ensure_ascii=False))
            for split, rows in manifests.items():
                archive.writestr(split+".jsonl", "\n".join(rows))
            archive.writestr("README.txt", "Human takes only. Obtain speaker permission before sharing. "
                "Dictionary metadata adapted from English Wiktionary contributors via "
                "https://kaikki.org/dictionary/Hausa/ (https://creativecommons.org/licenses/by-sa/4.0/), "
                "with marked headwords from https://hausadictionary.com/. "
                "Source IPA is the original draft; harshe is the reviewed label.")
