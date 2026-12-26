"""Verify real test artifacts and cache hits without submitting new requests."""

import json, sys
from pathlib import Path
import numpy as np
import soundfile as sf
from stable_edge import SR, split, VOICES, valid
import hashlib


def check(out):
    rows = list(map(json.loads, (out / "attempts.jsonl").read_text().splitlines()))[
        -20:
    ]
    assert len({r["id"] for r in rows}) == 20
    assert list(split("วันนี้มี ๑ คน, ราคา 25 บาท|ครบ 100 บาท")) == [
        "วันนี้มี หนึ่ง คน",
        "ราคา ยี่สิบห้า บาท",
        "ครบ หนึ่งร้อย บาท",
    ]
    assert list(split("ไม้ ไหม้ ไหม")) == ["ไม้ ไหม้ ไหม"]
    assert (
        "".join(split("นี่คือประโยคที่ยาวมากและจะต้องแบ่งออกเป็นคำให้ถูกต้อง"))
        == "นี่คือประโยคที่ยาวมากและจะต้องแบ่งออกเป็นคำให้ถูกต้อง"
    )
    for row in rows:
        role = row["id"][0]
        assert all(n <= 3 for _, n, _ in row["events"])
        for chunk, n, status in row["events"]:
            if status not in ("ok", "cache"):
                continue
            key = hashlib.sha256(
                ("v1/" + VOICES[role] + "/" + chunk).encode()
            ).hexdigest()
            x, sr = sf.read(out / "voice/edge-v1" / (key + ".wav"))
            assert sr == SR and valid(x)
        if row["result"] == "ok":
            x, sr = sf.read(out / (row["id"] + ".wav"))
            assert sr == SR and valid(x) and np.max(abs(x)) < 1
            if row["id"] == "M08":
                nz = np.flatnonzero(x)
                pause = (np.diff(nz).max() - 1) / sr
                assert pause >= 0.104
                print("M08 pause", round(pause, 3))
    for role in VOICES:
        subset = [r for r in rows if r["id"].startswith(role)]
        assert len(subset) == 10
        print(role, sum(r["result"] == "ok" for r in subset), "of 10")
    folder = out / "truth"
    timeline = json.loads((folder / "timeline.json").read_text())
    x, sr = sf.read(folder / "dialogue.wav")
    assert sr == SR and len(x) == 30 * SR
    for i, s in enumerate(timeline):
        part = x[3 * i * SR : 3 * (i + 1) * SR]
        a, b = round(s["from"] * SR), round(s["to"] * SR)
        assert valid(part[a:b]) and not np.any(part[:a]) and not np.any(part[b:])
        rms = np.sqrt(np.mean(part.reshape(90, -1) ** 2, axis=1))
        assert np.corrcoef(s["lip"], rms)[0, 1] > 0.85
    print("Verified dialogue, cue windows and mouth levels", len(timeline))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
