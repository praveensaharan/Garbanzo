import array
import struct
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from okaeri import config as cfg
from okaeri.app import build
from okaeri.voice import Voice, normalize_peak, trim_trailing_silence, wav


def pcm(samples):
    return array.array("h", samples).tobytes()


def test_wav_header():
    data = wav(pcm([0, 1000, -1000]), 22050)
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    assert struct.unpack("<I", data[24:28])[0] == 22050
    assert struct.unpack("<I", data[40:44])[0] == 6


def test_normalize_peak_to_60_percent():
    out = array.array("h")
    out.frombytes(normalize_peak(pcm([100, -2000, 500])))
    assert max(abs(x) for x in out) == int(0.6 * 32767)


def test_trim_keeps_short_tail():
    audio = pcm([5000] * 100 + [0] * 22050)
    trimmed = trim_trailing_silence(audio, 22050, keep_s=0.3)
    assert len(trimmed) // 2 == 100 + int(0.3 * 22050)


def test_tags_only_on_v3_family():
    assert Voice("k", "v", "eleven_v3")._body("hi", "[warmly]")["text"] == "[warmly] hi"
    body = Voice("k", "v", "eleven_multilingual_v2")._body("hi", "[warmly]")
    assert body["text"] == "hi" and body["voice_settings"]["stability"] == 0.75


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM"):
        monkeypatch.delenv(key, raising=False)
    settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                       audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl",
                       eleven_api_key="", perxona_publishable="")
    with TestClient(build(settings), client=("127.0.0.1", 50000)) as c:  # this computer (no passcode set)
        yield c


def test_config_and_pages(client):
    cfg_ = client.get("/api/config").json()
    assert cfg_["brain"] == "mock" and cfg_["tts"] is False and cfg_["perxona"] is False
    assert cfg_["children"][0]["id"] == "hana"
    assert client.get("/tablet").status_code == 200 and client.get("/parent").status_code == 200
    assert "Who says" in client.get("/").text  # the home page
    assert client.get("/api/connect-key").status_code == 404


def test_full_afternoon_over_http(client):
    with client.websocket_connect("/ws/parent") as ws:
        greet = client.post("/api/arrive", json={"child_id": "hana"}).json()
        assert "おかえり" in greet["reply"]
        assert ws.receive_json()["type"] == "arrived"
        turn = client.post("/api/turn", json={"child_id": "hana", "text": "けんたくんにおされた"}).json()
        assert turn["alert"]["severity"] == "watch"
        alert = ws.receive_json()
        assert alert["type"] == "alert" and "おされた" not in str(alert)
        recap = client.post("/api/parent/arrive", json={"child_id": "hana"}).json()
        assert "Hana" in recap["recap"]
    book = client.get("/api/parent/memory/hana").json()
    assert any(f["kind"] == "friend" for f in book["facts"])


def test_tts_without_key_is_204_and_never_free(client):
    assert client.post("/api/tts", json={"text": "anything"}).status_code == 204


def test_voice_note_upload_and_delivery(client):
    r = client.post("/api/parent/voice-note", data={"child_id": "hana"}, files={"audio": ("n.webm", b"fake", "audio/webm")})
    rid = r.json()["relay_id"]
    greet = client.post("/api/arrive", json={"child_id": "hana"}).json()
    assert any(item["id"] == rid and item["audio"] for item in greet["relay"])
    assert client.get(f"/api/relay/{rid}/audio").content == b"fake"


def test_health_reports_integrations_and_caps(client):
    h = client.get("/api/health").json()
    assert h["ok"] and h["integrations"]["brain"] == "mock" and h["integrations"]["face"] == "drawn"
    assert h["caps_today"]["tts_chars"]["limit"] == 3000
    assert h["usage_today"]["usd_total"] == 0


def test_stt_without_key_is_503(client):
    r = client.post("/api/stt", files={"audio": ("t.webm", b"x", "audio/webm")}, data={"lang": "ja"})
    assert r.status_code == 503


def test_talk_rate_limit(tmp_path, monkeypatch):
    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "AZURE_AI_ENDPOINT", "OKAERI_LLM"):
        monkeypatch.delenv(key, raising=False)
    settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                       audio_dir=tmp_path / "a", ledger_path=tmp_path / "u.jsonl", eleven_api_key="", rate_talk=2)
    with TestClient(build(settings), client=("127.0.0.1", 50000)) as c:  # this computer (no passcode set)
        assert c.post("/api/turn", json={"child_id": "hana", "text": "a"}).status_code == 200
        assert c.post("/api/turn", json={"child_id": "hana", "text": "b"}).status_code == 200
        r = c.post("/api/turn", json={"child_id": "hana", "text": "c"})
        assert r.status_code == 429 and "minute" in r.json()["detail"]


def test_homework_route(client):
    photo = (Path(__file__).resolve().parents[1] / "web/img/sample-worksheet.jpg").read_bytes()
    r = client.post("/api/homework", data={"child_id": "hana"}, files={"photo": ("w.jpg", photo, "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["homework"]["right"] == 6 and body["homework"]["total"] == 9
    assert "14" not in str(body)                                        # no answer leaves the server
    bad = client.post("/api/homework", data={"child_id": "hana"}, files={"photo": ("w.gif", b"GIF89a", "image/gif")})
    assert bad.status_code == 415
    big = client.post("/api/homework", data={"child_id": "hana"}, files={"photo": ("w.jpg", b"0" * 4_000_001, "image/jpeg")})
    assert big.status_code == 413


def test_door_arrival_is_ignored_right_after_a_greeting(client):
    assert "reply" in client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"}).json()
    assert client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"}).json() == {"skipped": True}
