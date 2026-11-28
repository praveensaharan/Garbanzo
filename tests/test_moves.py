"""うんどう (exercise time, rule S18): timing in code, effort is enough, the parent gets counts, no images."""

import array
import json
import struct
from datetime import datetime
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from okaeri import moves
from okaeri.brain import MockBrain
from okaeri.companion import Companion
from okaeri.memory import Memory
from okaeri.seed import seed_demo

ROOT = Path(__file__).resolve().parents[1]
ROUTINES = moves.load(ROOT / "web" / "motions" / "moves.json")
GENKI = ROUTINES["genki"]
NOW = datetime(2026, 11, 28, 16, 0)


def test_the_manifest_matches_the_clips_the_coach_performs():
    for rid, r in ROUTINES.items():
        assert (ROOT / "web" / r["file"].removeprefix("/static/")).is_file(), rid
        assert r["steps"][0]["start_ms"] == 0
        for a, b in zip(r["steps"], r["steps"][1:]):
            assert a["end_ms"] == b["start_ms"]
        for s in r["steps"]:
            assert s["go_ms"] - s["start_ms"] == r["lead_in"] * r["count_ms"]
            assert s["end_ms"] - s["go_ms"] == r["counts"] * r["count_ms"]
        assert r["duration_ms"] >= r["steps"][-1]["end_ms"]


def test_every_count_lands_on_its_beat():
    words = moves.timeline(GENKI)
    first = GENKI["steps"][0]
    assert words[0] == (0, "のびのび")
    assert words[1:9] == [(first["go_ms"] + i * 600, w) for i, w in enumerate(moves.COUNT_WORDS)]
    assert [w for _, w in words].count("いち") == len(GENKI["steps"])
    assert all(t < GENKI["duration_ms"] for t, _ in words)


def test_mix_places_each_word_at_its_time_and_never_wraps():
    rate = 1000
    loud = array.array("h", [30000] * 10).tobytes()
    pcm = array.array("h")
    pcm.frombytes(moves.mix([(100, "a"), (105, "a")], {"a": loud}, 200, rate))
    assert len(pcm) == 200
    assert pcm[99] == 0 and pcm[100] == 30000 and pcm[106] == 32767   # overlap clamps, never wraps negative
    assert pcm[115] == 0


def test_a_missing_word_is_silence_not_an_error():
    assert set(moves.mix([(0, "missing")], {}, 50, 1000)) == {0}


def test_scoring_effort_and_clamping():
    results = moves.score(GENKI, {"nobi": 0.9, "yoko": 0.1, "dance": 7})   # a share above 1 is clamped, not trusted
    assert [r.moved for r in results] == [True, False, True]
    assert [r.moved for r in moves.score(GENKI, {"nobi": "lots", "yoko": None})] == [False, False, False]


@given(st.dictionaries(st.sampled_from(["nobi", "yoko", "dance", "other"]), st.floats(-5, 5, allow_nan=False)))
def test_the_cheer_never_says_wrong(active):
    line = moves.cheer("ハナ", moves.score(GENKI, active))
    assert not any(w in line for w in ("だめ", "ちがう", "できなかった", "まちがい", "wrong"))
    assert "ハナちゃん" in line


def make():
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    return Companion(mem, MockBrain(), notify=sent.append, clock=lambda: NOW), mem, sent


def test_exercise_done_tells_the_parent_counts_and_gives_the_song_a_fact():
    comp, mem, sent = make()
    plan = comp.exercise_start("hana", ROUTINES)
    assert plan["routine"] == "genki" and [s["name"] for s in plan["steps"]] == ["のびのび", "よこまげ", "おかえりダンス"]
    res = comp.exercise_done("hana", plan["routine"], {"nobi": 0.8, "yoko": 0.6, "dance": 0.9}, ROUTINES)
    assert res.source == "template" and "ぜんぶ" in res.reply and res.emotion in ("joy", "excitement", "admiration")
    msg = next(m for m in sent if m["type"] == "exercise")
    assert msg["moved"] == 3 and msg["total"] == 3 and "Moved along in 3 of 3" in msg["line"]
    assert "0.8" not in json.dumps(msg)                                      # counts, not measurements
    assert any(f["text"] == "おかえりダンスを おどった" for f in mem.facts("hana"))    # today's song can sing it
    assert any(e["kind"] == "ask_about" and e["data"]["item"] == "the Okaeri dance"
               for e in mem.events_on("hana", NOW.date().isoformat()))


def test_exercise_is_limited_per_day_and_routines_alternate():
    comp, _, _ = make()
    seen = []
    for _ in range(moves.PER_DAY):
        plan = comp.exercise_start("hana", ROUTINES)
        seen.append(plan["routine"])
        comp.exercise_done("hana", plan["routine"], {}, ROUTINES)
    assert seen[:2] == ["genki", "ugoku"]
    assert comp.exercise_start("hana", ROUTINES) is None


def test_an_unknown_routine_is_refused():
    comp, _, _ = make()
    with pytest.raises(ValueError):
        comp.exercise_done("hana", "../etc", {}, ROUTINES)


def test_the_vrma_clips_are_valid_glb_with_the_humanoid_extension():
    for f in (ROOT / "web" / "motions").glob("*.vrma"):
        data = f.read_bytes()
        magic, version, length = struct.unpack("<4sII", data[:12])
        assert magic == b"glTF" and version == 2 and length == len(data), f.name
        clen, ctype = struct.unpack("<I4s", data[12:20])
        gltf = json.loads(data[20:20 + clen])
        bones = gltf["extensions"]["VRMC_vrm_animation"]["humanoid"]["humanBones"]
        assert {"hips", "spine", "head", "leftUpperArm", "rightUpperLeg"} <= set(bones), f.name
        assert gltf["animations"][0]["channels"], f.name


@pytest.fixture
def client(tmp_path, monkeypatch):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from okaeri import config as cfg
    from okaeri.app import build

    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM", "OKAERI_PASSCODE"):
        monkeypatch.delenv(key, raising=False)
    settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                       audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl", eleven_api_key="",
                       perxona_publishable="", guard_url="", passcode="")
    with TestClient(build(settings), client=("127.0.0.1", 50000)) as c:
        yield c


def test_exercise_routes_end_to_end_without_a_voice(client):
    from okaeri.voice import wav_ms

    plan = client.post("/api/exercise", json={"child_id": "hana"}).json()
    assert plan["routine"] == "genki" and plan["coach"].endswith(".vrm") and plan["file"].endswith(".vrma")
    audio = client.get(plan["audio"])
    assert audio.status_code == 200 and audio.content[:4] == b"RIFF"
    assert abs(wav_ms(audio.content) - plan["duration_ms"]) < 5          # silent, but exactly as long as the routine
    assert client.get(plan["file"]).status_code == 200
    assert client.get(plan["coach"]).status_code == 200
    done = client.post("/api/exercise/done", json={"child_id": "hana", "routine": plan["routine"],
                                                   "active": {"nobi": 0.7, "yoko": 0.5, "dance": 0.9}}).json()
    assert "ハナちゃん" in done["reply"] and done["source"] == "template"
    assert client.app.state.hub.recent[-1]["type"] == "exercise"
    assert client.post("/api/exercise/done", json={"child_id": "hana", "routine": "nope", "active": {}}).status_code == 400
    assert client.post("/api/exercise", json={"child_id": "nobody"}).status_code == 404
    assert client.get("/api/exercise/audio/nope").status_code == 404
