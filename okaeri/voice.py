"""ElevenLabs text-to-speech, shaped for the Perxona avatar.

`presentWithAudio()` needs a complete WAV or MP3, so we ask ElevenLabs for raw
PCM (22.05 kHz, allowed on the Creator plan) and wrap it in a WAV header.
Tricks learned from the organiser's own Maker demo:

* a fixed seed and stability 0.75 so the voice sounds the same every line;
* audio tags (e.g. [warmly]) only on the v3/v4 family, chosen by the director;
* trailing silence trimmed to 0.3 s, peaks normalised to 60% (loud clips distort);
* replies capped at 320 characters; a small LRU cache; warm up the voice at start;
* only text this server just produced may be voiced (no free TTS endpoint).
"""

from __future__ import annotations

import array
import struct
import time
from collections import OrderedDict

import httpx

from .usage import Ledger

RATE = 22050
TAG_MODELS = ("eleven_v3", "eleven_v4")


def wav(pcm: bytes, rate: int = RATE) -> bytes:
    """Raw 16-bit mono little-endian PCM → a WAV file."""
    header = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
    header += b"data" + struct.pack("<I", len(pcm))
    return header + pcm


def wav_ms(data: bytes) -> int:
    """Length of a WAV made by `wav()` (16-bit mono), in milliseconds."""
    if len(data) < 44 or data[:4] != b"RIFF":
        return 0
    rate = struct.unpack("<I", data[24:28])[0] or RATE
    return round((len(data) - 44) / (rate * 2) * 1000)


def _samples(pcm: bytes) -> array.array:
    a = array.array("h")
    a.frombytes(pcm[: len(pcm) - (len(pcm) % 2)])
    return a


def trim_trailing_silence(pcm: bytes, rate: int = RATE, keep_s: float = 0.3, threshold: int = 500) -> bytes:
    a = _samples(pcm)
    last = len(a) - 1
    while last >= 0 and abs(a[last]) < threshold:
        last -= 1
    end = min(len(a), last + 1 + int(keep_s * rate))
    return a[:end].tobytes()


def normalize_peak(pcm: bytes, target: float = 0.6) -> bytes:
    a = _samples(pcm)
    if not a:
        return pcm
    peak = max(abs(x) for x in a) or 1
    scale = (target * 32767) / peak
    return array.array("h", (max(-32768, min(32767, int(x * scale))) for x in a)).tobytes()


class Voice:
    def __init__(self, api_key: str, voice_id: str, model: str = "eleven_v4", cache_size: int = 300,
                 ledger: Ledger | None = None):
        self.api_key = api_key
        self.ledger = ledger
        self.voice_id = voice_id
        self.model = model
        self.cache: OrderedDict[str, bytes] = OrderedDict()
        self.cache_size = cache_size
        self._allowed: dict[str, float] = {}

    @property
    def ready(self) -> bool:
        return bool(self.api_key and self.voice_id)

    def allow(self, text: str, ttl_s: int = 900) -> None:
        self._allowed[text] = time.time() + ttl_s
        if len(self._allowed) > 2000:
            now = time.time()
            self._allowed = {t: e for t, e in self._allowed.items() if e > now}

    def is_allowed(self, text: str) -> bool:
        return self._allowed.get(text, 0) > time.time()

    def _body(self, text: str, tag: str) -> dict:
        tagged = self.model.startswith(TAG_MODELS)
        body = {"text": f"{tag} {text}".strip() if tagged and tag else text, "model_id": self.model, "seed": 8}
        if not tagged:
            body["voice_settings"] = {"stability": 0.75, "similarity_boost": 0.9, "style": 0, "use_speaker_boost": True}
        return body

    def cached(self, text: str, tag: str = "") -> bool:
        return f"{self.model}|{tag}|{text.strip()[:320]}" in self.cache

    async def speak(self, text: str, tag: str = "") -> bytes | None:
        """WAV bytes, or None when ElevenLabs isn't configured (the client then uses Perxona's own voice)."""
        if not self.ready:
            return None
        text = text.strip()[:320]
        key = f"{self.model}|{tag}|{text}"
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}",
                params={"output_format": f"pcm_{RATE}"},
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
                json=self._body(text, tag),
            )
            resp.raise_for_status()
        if self.ledger:  # cached replays are free; only real synthesis is counted (rule A6)
            self.ledger.record("elevenlabs", "tts_chars", len(self._body(text, tag)["text"]), model=self.model)
        audio = wav(normalize_peak(trim_trailing_silence(resp.content)))
        self.cache[key] = audio
        if len(self.cache) > self.cache_size:
            self.cache.popitem(last=False)
        return audio

    async def warm_up(self) -> None:
        if self.ready:
            try:
                await self.speak("おかえり！")
            except Exception:  # a cold voice is slow, not fatal
                pass
