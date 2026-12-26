"""Verified 24 kHz speech, with resumable phrase caching."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.request import getproxies, proxy_bypass

import aiohttp
import edge_tts
from edge_tts.communicate import SSL_CTX
from edge_tts.exceptions import EdgeTTSException
import numpy as np
import soundfile as sf

from voices import SR, filter_pcm

VOICES = {"F": "th-TH-PremwadeeNeural", "M": "th-TH-NiwatNeural"}
BREAKS = {
    "ถ้าโกหกไม่ได้หนึ่งวัน": "ถ้าโกหกไม่ได้|หนึ่งวัน",
    "แล้วต้องมาสัมภาษณ์งาน": "แล้วต้องมา|สัมภาษณ์งาน",
    "ทำไมถึงอยากทำงานที่นี่คะ": "ทำไมถึงอยาก|ทำงานที่นี่คะ",
    "แล้วทำไมเลือกบริษัทเรา": "แล้วทำไม|เลือกบริษัทเรา",
    "ที่อื่นเขาไม่รับครับ": "ที่อื่น|เขาไม่รับครับ",
    "งั้นเริ่มงานพรุ่งนี้เลยค่ะ": "งั้นเริ่มงาน|พรุ่งนี้เลยค่ะ",
    "ผมเก่งขนาดนั้นเลยเหรอ": "ผมเก่งขนาดนั้น|เลยเหรอ",
    "คนอื่นเขาไม่มาค่ะ": "คนอื่น|เขาไม่มาค่ะ",
}
DIGITS = ("ศูนย์", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า")
UNITS = ("", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน")


def number(match):
    """Read integers, preserving leading zeros and long identifiers digit by digit."""
    raw = match[0]
    if len(raw) > 6 or int(raw[0]) == 0:
        return " ".join(DIGITS[int(ch)] for ch in raw)
    words = []
    for power, char in reversed(list(enumerate(reversed(raw)))):
        value = int(char)
        if not value:
            continue
        word = DIGITS[value]
        if power == 1 and value in (1, 2):
            word = "ยี่" if value == 2 else ""
        if power == 0 and value == 1 and words:
            word = "เอ็ด"
        words.append(word + UNITS[power])
    return "".join(words)


def split(text):
    text = re.sub(r"\d+", number, text)
    for part in re.split(r"[|.!?。…\n,]+", BREAKS.get(text, text)):
        part = part.strip()
        if not part:
            continue
        if len(part) <= 20:
            yield part
            continue
        js = "console.log(JSON.stringify([...new Intl.Segmenter('th',{granularity:'word'}).segment(process.argv[1])].map(x=>x.segment)))"
        words = json.loads(subprocess.check_output(["node", "-e", js, "--", part]))
        buf = ""
        for word in words:
            if buf.strip() and len(buf + word) > 20:
                yield buf.strip()
                buf = ""
            buf += word
        if buf.strip():
            yield buf.strip()


def valid(x):
    return len(x) > SR * 0.10 and np.isfinite(x).all() and np.max(abs(x)) > 0.003


async def request(voice, text, rate):
    SSL_CTX.load_default_certs()
    routes = getproxies()
    proxy = (
        None
        if proxy_bypass("speech.platform.bing.com")
        else routes.get("wss") or routes.get("https")
    )
    data = bytearray()
    client = edge_tts.Communicate(text, voice, proxy=proxy, rate=rate, max_retries=0)
    async for part in client.stream():
        if part["type"] == "audio":
            data.extend(part["data"])
    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-xerror",
            "-i",
            "-",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "1",
            "-",
        ],
        input=data,
    )
    x = np.frombuffer(pcm, "<f4")
    if not valid(x):
        raise ValueError("empty speech")
    active = np.flatnonzero(abs(x) > 0.008 * np.max(abs(x)))
    return x[max(0, active[0] - 480) : active[-1] + 960]


async def phrase(voice, text, cache, events):
    key = hashlib.sha256(("v1/" + voice + "/" + text).encode()).hexdigest()
    path = cache / (key + ".wav")
    if path.exists():
        try:
            x, sr = sf.read(path)
            if sr == SR and x.ndim == 1 and valid(x):
                events.append([text, 0, "cache"])
                return x
        except (RuntimeError, ValueError):
            pass
    for attempt, rate in enumerate(["+0%", "+2%", "-2%"], 1):
        try:
            x = await asyncio.wait_for(request(voice, text, rate), timeout=22)
            if not valid(x):
                raise ValueError("short speech")
        except (aiohttp.ClientConnectorCertificateError, aiohttp.ClientSSLError):
            raise
        except (
            aiohttp.ClientError,
            EdgeTTSException,
            TimeoutError,
            subprocess.CalledProcessError,
            ValueError,
        ) as exc:
            events.append([text, attempt, type(exc).__name__])
            if attempt == 3 or getattr(exc, "status", 0) in (401, 403):
                raise
            await asyncio.sleep(2**attempt)
            continue
        with tempfile.NamedTemporaryFile(dir=cache, suffix=".wav", delete=False) as f:
            sf.write(f, x, SR, subtype="FLOAT", format="WAV")
        os.replace(f.name, path)
        events.append([text, attempt, "ok"])
        return sf.read(path)[0]


async def line(role, text, cache, events):
    cache.mkdir(parents=True, exist_ok=True)
    parts = []
    for chunk in split(text):
        if parts:
            parts.append(np.zeros(round(0.105 * SR)))
        parts.append(await phrase(VOICES[role], chunk, cache, events))
    if not parts:
        raise ValueError("Empty line")
    x = np.concatenate(parts)
    if len(x) > 2.56 * SR:
        x = filter_pcm(x, "atempo=" + str(len(x) / (2.50 * SR)))
    if not valid(x) or len(x) > 2.64 * SR:
        raise ValueError("Split into shorter shots")
    return x * 0.78 / np.max(abs(x))


def speech(lines, cache):
    return [asyncio.run(line(w, t, cache / "edge-v1", [])) for w, t, *_ in lines]


def preview(lines, cache, report):
    """Explicit preview only. Keep real Premwadee lines, substitute failed ones."""
    latest = {
        row["text"]: row["result"]
        for row in map(json.loads, report.read_text().splitlines())
        if row["id"].startswith("F")
    }
    substitutions = {
        text
        for text, result in latest.items()
        if result == "ConnectionClosedBeforeAudio"
    }
    waves = []
    for role, text, *_ in lines:
        pitch_up = role == "F" and text in substitutions
        x = asyncio.run(line("M" if pitch_up else role, text, cache / "edge-v1", []))
        if pitch_up:
            print("Preview only: pitch-shifted Niwat:", text, flush=True)
            x = filter_pcm(x, "rubberband=pitch=1.34:formant=shifted")
            x = x * 0.78 / np.max(abs(x))
        waves.append(x)
    return waves
