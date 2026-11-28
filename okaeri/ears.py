"""Listening: ElevenLabs Scribe speech-to-text (batch).

The tablet records one utterance (it stops by itself after a short silence) and posts it here; the key stays
on the server. Audio is sent to ElevenLabs for transcription and is never stored by Okaeri.

Realtime Scribe (partial transcripts while the child speaks) is a later upgrade; one clip per turn is
simpler, robust on venue Wi-Fi, and fast enough for short sentences.
"""

from __future__ import annotations

import time

import httpx

from .usage import Ledger

MODELS = ("scribe_v3", "scribe_v2", "scribe_v1")  # first that the account accepts
MAX_BYTES = 3_000_000  # ~1 minute of compressed audio; a child's turn is a few seconds


class Ears:
    def __init__(self, api_key: str, ledger: Ledger | None = None, transport: httpx.BaseTransport | None = None):
        self.api_key = api_key
        self.ledger = ledger
        self.model: str | None = None
        self.client = httpx.Client(timeout=30, headers={"xi-api-key": api_key}, transport=transport)

    @property
    def ready(self) -> bool:
        return bool(self.api_key)

    def transcribe(self, audio: bytes, filename: str, content_type: str, language: str | None = None) -> dict:
        if not audio:
            raise ValueError("empty audio")
        if len(audio) > MAX_BYTES:
            raise ValueError("audio too long")
        started = time.perf_counter()
        last_error = ""
        for model in ([self.model] if self.model else list(MODELS)):
            data = {"model_id": model, "tag_audio_events": "false"}
            if language:
                data["language_code"] = language
            resp = self.client.post(
                "https://api.elevenlabs.io/v1/speech-to-text", data=data, files={"file": (filename, audio, content_type)}
            )
            if resp.status_code == 200:
                self.model = model
                body = resp.json()
                seconds = max((w.get("end", 0) for w in body.get("words", []) if isinstance(w, dict)), default=0)
                if self.ledger:
                    self.ledger.record("elevenlabs", "stt_seconds", round(seconds, 1), model=model)
                return {
                    "text": (body.get("text") or "").strip(),
                    "language": body.get("language_code"),
                    "seconds": round(seconds, 1),
                    "latency_ms": round((time.perf_counter() - started) * 1000),
                    "model": model,
                }
            last_error = f"{resp.status_code} {resp.text[:120]}"
            if resp.status_code not in (400, 422):
                break
        raise RuntimeError(f"speech-to-text failed: {last_error}")
