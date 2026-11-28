"""Eleven Music: the only file that calls the Music API (rule A1).

* Always sends `model_id` (the API's default is the deprecated music_v1) and a `composition_plan`, never a free
  prompt, so the song has exactly the lines both safety keys passed (song.py).
* Asks for raw PCM at 44.1 kHz and wraps it in a WAV, the same path TTS takes to `presentWithAudio()`, with peaks
  normalised like speech. If PCM is refused, it switches once to MP3 and remembers.
* The Music API is for paid plans only. A free key answers 402; the adapter remembers that and never asks again,
  so the caller falls back to the v4 voice singing the lines.
* Credits per song are not documented, so they are measured: the account's `character_count` is read before and
  after each song and the difference goes in the usage ledger (rule A6) as `music_credits`.
"""

from __future__ import annotations

import time

import httpx

from .usage import Ledger
from .voice import normalize_peak, wav

API = "https://api.elevenlabs.io"
PCM_RATE = 44100
PCM = f"pcm_{PCM_RATE}"
MP3 = "mp3_44100_128"


class MusicUnavailable(RuntimeError):
    """This key cannot make music (free plan, or no key). Not worth retrying today."""


class Music:
    def __init__(self, api_key: str, model: str = "music_v2_5", ledger: Ledger | None = None,
                 transport: httpx.BaseTransport | None = None, timeout_s: float = 120.0):
        self.api_key, self.model, self.ledger = api_key, model, ledger
        self.client = httpx.Client(base_url=API, timeout=timeout_s, transport=transport,
                                   headers={"xi-api-key": api_key})
        self.output = PCM
        self.available: bool | None = None if api_key else False   # None = not tried yet
        self.note = "" if api_key else "no ElevenLabs key"
        self.last_ms = 0
        self.last_credits: int | None = None

    @property
    def ready(self) -> bool:
        return bool(self.api_key) and self.available is not False

    def _credits_used(self) -> int | None:
        try:
            resp = self.client.get("/v1/user/subscription", timeout=10)
            resp.raise_for_status()
            return int(resp.json()["character_count"])
        except Exception:
            return None

    def _post(self, body: dict) -> httpx.Response:
        return self.client.post("/v1/music", params={"output_format": self.output}, json=body)

    def compose(self, plan: dict) -> tuple[bytes, str]:
        """(audio, mime type) for a composition plan. Raises MusicUnavailable on a plan that can't make music."""
        if not self.ready:
            raise MusicUnavailable(self.note or "music is not available")
        body = {"model_id": self.model, "composition_plan": plan}
        before = self._credits_used()
        started = time.perf_counter()
        resp = self._post(body)
        if resp.status_code in (400, 403, 422) and self.output == PCM:
            self.output = MP3            # some plans refuse raw PCM: MP3 also plays through presentWithAudio()
            resp = self._post(body)
        self.last_ms = round((time.perf_counter() - started) * 1000)
        if resp.status_code == 402:
            self.available = False
            self.note = "Music needs a paid ElevenLabs plan (the free tier has no Music API)"
            raise MusicUnavailable(self.note)
        resp.raise_for_status()
        self.available, self.note = True, ""
        after = self._credits_used()
        self.last_credits = after - before if before is not None and after is not None else None
        if self.ledger:
            if self.last_credits is not None:
                self.ledger.record("elevenlabs", "music_credits", self.last_credits, model=self.model)
            self.ledger.record("elevenlabs", "music_songs", 1, model=self.model, ms=self.last_ms,
                               credits=self.last_credits, format=self.output,
                               song_id=resp.headers.get("song-id"))
        if self.output == PCM:
            return wav(normalize_peak(resp.content), rate=PCM_RATE), "audio/wav"
        return resp.content, "audio/mpeg"

    def status(self) -> dict:
        return {"model": self.model, "available": self.available, "note": self.note,
                "last_ms": self.last_ms, "last_credits": self.last_credits}
