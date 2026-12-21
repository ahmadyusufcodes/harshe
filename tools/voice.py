"""Local Harshe -> Hausa MMS/VITS with explicit vowel timing and Praat F0."""
import io
import json
import re
import wave
from pathlib import Path

import numpy as np
import parselmouth as pm
import torch
from parselmouth.praat import call
from transformers import VitsModel

from translit import CP_CONS, CP_SHORT, CP_LONG, TONE_MARKS

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "dist"
LETTERS = {chr(cp): name for table in (CP_CONS, CP_SHORT, CP_LONG)
           for name, cp in table.items()}
APPROX = {"ʔ": "'", "ʔy": "'y", "ɽ": "r", "p": "f"}


def decode(text):
    """Return model input and (start, end, tone, heavy) vowel spans."""
    word = ""
    spans = []
    for index, ch in enumerate(text):
        if ch in TONE_MARKS:
            if not spans or spans[-1][1] != len(word) or spans[-1][2]:
                raise ValueError("Place one tone immediately after a vowel.")
            spans[-1][2] = TONE_MARKS[ch]
        elif ch.isspace():
            word += " "
        elif ch in LETTERS:
            name = LETTERS[ch]
            if name in CP_SHORT:
                long = ord(ch) in CP_LONG.values()
                if (not long and name in "iu" and word.endswith("a") and
                        spans and not spans[-1][3] and
                        text[index+1:index+2] not in TONE_MARKS):
                    spans[-1][1] += 1
                    spans[-1][3] = True
                else:
                    spans.append([len(word), len(word)+1, None, long])
            word += APPROX.get(name, name)
        else:
            raise ValueError(f"Unsupported character: {ch}")
    if not spans:
        raise ValueError("Write at least one vowel in each phrase.")
    return word, spans


def plan_frames(natural, word, spans, speed, step):
    """Keep the two boundary blanks independent of the vowel lengths."""
    frames = natural.copy()
    frames[0] = np.clip(frames[0], 5, 10)
    # The model uses the last blank to finish articulating and decay.
    frames[-1] = np.clip(frames[-1], 16, 26)
    for n, c in enumerate(word):
        if c in CP_SHORT:
            continue
        i = 2*n+1
        j = min(i+2, len(frames)-1)
        part = frames[i:j]
        duration = part.sum()*step
        lo, hi = (.065, .14) if c == " " else (.078, .145)
        wanted = np.clip(duration*1.12, lo, hi)
        part[:] = np.maximum(1, np.rint(part* wanted/duration/speed))

    targets = []
    for first, last, tone, heavy in spans:
        i, j = 2*first+1, min(2*last+1, len(frames)-1)
        part = frames[i:j]
        # Preserve some context-dependent timing, especially phrase-final lengthening.
        goal = .235 if heavy else .13
        duration = goal + .25*np.clip(part.sum()*step-goal, -.06, .08)
        if last == len(word):
            duration += .03
        part[:] = np.maximum(1, np.rint(part*duration/(step*speed*part.sum())))
        targets.append((frames[:i].sum()*step, frames[:j].sum()*step, tone))
    return frames, targets


def retune(samples, rate, targets):
    sound = pm.Sound(samples.astype(float), rate)
    pitch = sound.to_pitch(pitch_floor=65, pitch_ceiling=400)
    f = pitch.selected_array["frequency"]
    if not np.any(f):
        return samples
    # Follow the speaker's contour. Interpolate small shifts in semitones
    # through voiced consonants instead of resetting pitch at vowel edges.
    voiced = f[f > 0]
    base = np.median(voiced)
    points = []
    for start, end, tone in targets:
        # Compensate for the voice's own rise or fall at the vowel centre.
        # Cap the correction to avoid large shifts on irregular voicing.
        local = f[(pitch.xs() >= start) & (pitch.xs() <= end) & (f > 0)]
        correction = 0
        if tone and len(local):
            correction = np.clip(12*np.log2(base/np.median(local)), -2, 2)
        if tone == "F":
            points.extend([(start+.2*(end-start), correction+1.6),
                           (end-.2*(end-start), correction-1.6)])
        else:
            points.append(((start+end)/2, correction+{"H": 1.5, "L": -1.5, None: 0}[tone]))
    times, shifts = zip(*points)
    offsets = np.clip(np.interp(pitch.xs(), times, shifts), -3, 3)
    manipulation = call(sound, "To Manipulation", .01, 65, 400)
    tier = call("Create PitchTier", "tones", 0, sound.duration)
    for t, hz, offset in zip(pitch.xs(), f, offsets):
        if not hz:
            continue
        call(tier, "Add point", t, hz * 2**(offset/12))
    call([tier, manipulation], "Replace pitch tier")
    return call(manipulation, "Get resynthesis (overlap-add)").values[0]


class Voice:
    def __init__(self):
        torch.set_num_threads(4)
        self.model = VitsModel.from_pretrained(MODEL, local_files_only=True).eval()
        self.model.noise_scale_duration = .12
        self.model.noise_scale = .45
        self.rate = self.model.config.sampling_rate
        self.hop = int(np.prod(self.model.config.upsample_rates))
        self.vocab = json.loads((MODEL/"vocab.json").read_text())

    @torch.inference_mode()
    def phrase(self, text, speed):
        word, spans = decode(text)
        ids = [0]
        for c in word:
            ids.extend([self.vocab[c], 0])
        targets = []

        def timing(module, args, log_duration):
            natural = log_duration.exp().ceil().flatten().numpy()
            frames, tones = plan_frames(natural, word, spans, speed, self.hop/self.rate)
            targets.extend(tones)
            return (torch.from_numpy(frames).reshape_as(log_duration)-.25).log()

        torch.manual_seed(17)
        hook = self.model.duration_predictor.register_forward_hook(timing)
        try:
            samples = self.model(torch.tensor([ids])).waveform[0].numpy()
        finally:
            hook.remove()
        if any(t[2] for t in targets):
            samples = retune(samples, self.rate, targets)
        return samples

    def render(self, text, speed=1):
        if len(text) > 240 or not .65 <= speed <= 1.5:
            raise ValueError("Use up to 240 characters and 0.65–1.5× speed.")
        chunks = []
        for part in re.split(r"([.,!?;:\n–—-]+)", text):
            if not part.strip():
                if "\n" in part and chunks:
                    chunks.append(np.zeros(self.rate//4))
                continue
            if part[0] in ".,!?;:–—-":
                if chunks:
                    chunks.append(np.zeros(self.rate//(6 if part[0]=="," else 3)))
                continue
            chunks.append(self.phrase(part.strip(), speed))
        if not chunks:
            raise ValueError("Enter some Harshe text.")
        audio = np.concatenate(chunks)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out:
            out.setparams((1, 2, self.rate, 0, "NONE", ""))
            out.writeframes((audio * (30000/max(.01, abs(audio).max()))).astype("<i2").tobytes())
        return buf.getvalue()
