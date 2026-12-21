"""Run with .voice/bin/python -m pytest tests/test_voice.py."""
import io
import sys
import wave
from pathlib import Path

import pytest

pm = pytest.importorskip("parselmouth")
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from translit import to_harshe
from voice import Voice, decode, plan_frames


def test_pacing():
    # Recorded model predictions for "sannu da aiki", 16 ms per frame.
    natural = np.array([7,17,6,1,3,2,2,2,2,2,2,1,1,1,1,3,2,2,2,2,2,1,3,3,4,5,20], float)
    word, spans = decode(to_harshe("sannu da aiki"))
    assert len(natural) == 2*len(word)+1
    frames, targets = plan_frames(natural, word, spans, 1, .016)
    assert frames[1:3].sum() <= 10
    assert frames[13:15].sum() >= 4
    assert frames[-1] == natural[-1]
    assert frames[-2] >= 8
    assert targets[-1][1] == pytest.approx(frames[:-1].sum()*.016)


def test_nuclei():
    assert decode(to_harshe("háusá")) == ("hausa", [[1,3,"H",True],[4,5,"H",False]])
    assert decode(to_harshe("àí"))[1] == [[0,1,"L",False],[1,2,"H",False]]
    assert decode(to_harshe("bàabá"))[1] == [[1,2,"L",True],[3,4,"H",False]]
    with pytest.raises(ValueError):
        decode(to_harshe("b́a"))


def test_audio():
    voice = Voice()

    def render(s, speed=1):
        with wave.open(io.BytesIO(voice.render(to_harshe(s), speed))) as wav:
            assert wav.getframerate() == 16000
            pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
            assert np.std(pcm) > 100
            return pm.Sound(pcm.astype(float), 16000)

    def median(sound):
        f = sound.to_pitch(pitch_floor=65, pitch_ceiling=400).selected_array["frequency"]
        return np.median(f[f>0])

    high = render("báabáa")
    low = render("bàabàa")
    assert median(high) > median(low)
    assert high.duration > render("bábá").duration
    assert render("sànnú", .7).duration > render("sànnú", 1.5).duration
    assert render("mùtûm, háusá.").duration > .5
    pitch = render("sànnú").to_pitch(pitch_floor=65, pitch_ceiling=400)
    f = pitch.selected_array["frequency"]
    voiced = f[f>0]
    assert np.median(voiced[-8:]) > np.median(voiced[:8])
