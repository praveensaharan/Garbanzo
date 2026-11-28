import json

import httpx
import pytest
from fastapi import HTTPException

from okaeri.ears import Ears
from okaeri.guards import DailyCap, RateLimit
from okaeri.usage import Ledger


def test_rate_limit_refuses_and_gives_back():
    rate = RateLimit(2, "messages")
    rate.take()
    stamp = rate.take()
    with pytest.raises(HTTPException) as err:
        rate.take()
    assert err.value.status_code == 429
    rate.give_back(stamp)
    rate.take()  # the refund made room again


def test_daily_cap_reads_the_ledger(tmp_path):
    ledger = Ledger(tmp_path / "usage.jsonl")
    cap = DailyCap(ledger, "elevenlabs", "tts_chars", 100, "voice")
    ledger.record("elevenlabs", "tts_chars", 90)
    cap.check()
    with pytest.raises(HTTPException):
        cap.check(extra=20)
    assert cap.status() == {"used": 90, "limit": 100, "left": 10}


def test_ledger_survives_a_restart_and_holds_no_text(tmp_path):
    path = tmp_path / "usage.jsonl"
    Ledger(path).record("foundry", "llm_call", 1, model="gpt5mini")
    assert Ledger(path).today("foundry", "llm_call") == 1
    row = json.loads(path.read_text().splitlines()[0])
    assert set(row) == {"ts", "provider", "kind", "units", "model"}


def scribe(responses, seen):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        status, body = responses.pop(0)
        return httpx.Response(status, json=body)
    return httpx.MockTransport(handler)


def test_ears_falls_back_to_an_older_scribe_model_and_meters_seconds(tmp_path):
    ledger = Ledger(tmp_path / "u.jsonl")
    seen = []
    ok = {"text": "ただいま", "language_code": "jpn", "words": [{"text": "ただいま", "start": 0.1, "end": 0.9}]}
    ears = Ears("k", ledger, transport=scribe([(422, {"detail": "unknown model"}), (200, ok)], seen))
    out = ears.transcribe(b"audio", "t.webm", "audio/webm", "ja")
    assert out["text"] == "ただいま" and out["model"] == "scribe_v2" and out["seconds"] == 0.9
    assert ears.model == "scribe_v2"            # remembered for next time
    assert ledger.today("elevenlabs", "stt_seconds") == 0.9
    assert seen[0].headers["xi-api-key"] == "k"


def test_ears_rejects_empty_and_huge_audio():
    ears = Ears("k", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(ValueError):
        ears.transcribe(b"", "t.webm", "audio/webm")
    with pytest.raises(ValueError):
        ears.transcribe(b"x" * 3_000_001, "t.webm", "audio/webm")
