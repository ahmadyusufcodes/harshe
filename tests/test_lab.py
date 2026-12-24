import io
import sys
import wave
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("parselmouth")
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from lab import Lab, validate
from translit import to_harshe


def test_lab(tmp_path):
    lab = Lab(tmp_path)
    entries = list(lab.prompts.values())
    assert len([p for p in entries if p["kind"]=="Dictionary"])==2271
    assert len({p["text"] for p in entries if p["label"]=="baba"})==4
    key = entries[0]["id"]
    text = entries[0]["text"]
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setparams((1,2,48000,0,"NONE",""))
        w.writeframes((5000*np.sin(2*np.pi*200*np.arange(24000)/48000)).astype("<i2").tobytes())
    take=lab.take(key,"A","Kano",buf.getvalue())
    assert abs(lab.state()["takes"][0]["stats"]["hz"]-200)<3
    review=dict(op="review",id=key,text=text,approved=take,holdout=False,
                rating="Wrong",issues=["Tone"],notes="test")
    with pytest.raises(ValueError):
        lab.action(dict(review,id=entries[1]["id"]))
    with pytest.raises(ValueError):
        validate(to_harshe("sannu"))
    lab.action(review)
    assert lab.recorded(text,"A","Kano")==buf.getvalue()
    joined=lab.recorded(text+" "+text+".","A","Kano")
    with wave.open(io.BytesIO(joined)) as w:
        assert w.getnframes()>24000
    with pytest.raises(ValueError):
        lab.recorded(text,"B","Kano")
    with pytest.raises(ValueError):
        lab.action(dict(op="delete",id=key,take=take))
    lab.action(dict(review,holdout=True))
    with pytest.raises(ValueError):
        lab.recorded(text,"A","Kano")
    archive=io.BytesIO()
    lab.export(archive)
    with zipfile.ZipFile(archive) as z:
        assert not z.read("train.jsonl")
        assert z.read("test.jsonl")
    lab.action(dict(review,approved=None))
    lab.action(dict(op="delete",id=key,take=take))
    assert not lab.state()["takes"]


def test_catalogue_includes_hausadict_prompts(tmp_path):
    lab = Lab(tmp_path)
    prompts = [p for p in lab.prompts.values() if p["kind"] == "HausaDict"]
    if not prompts:
        pytest.skip("no HausaDictionary import present")
    assert any("source has no tone marks" in p["gloss"] for p in prompts)
    assert any("source has no tone marks" not in p["gloss"] for p in prompts)
    for prompt in prompts:
        assert prompt["label"]
        if "source has no tone marks" in prompt["gloss"]:
            continue  # editable draft, like Kaikki records without IPA
        validate(prompt["text"])
