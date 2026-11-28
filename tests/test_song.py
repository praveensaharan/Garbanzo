"""今日のうた (today's song, rule S17): code picks the happy facts, the model writes four lines, both keys check
them, and only then does Eleven Music (or the v4 voice) sing them. Nothing tied to a flag is ever sung."""

import json
import struct
from datetime import datetime

import httpx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from okaeri import song
from okaeri.brain import LyricsOut, MockBrain
from okaeri.companion import Companion
from okaeri.guard_policy import Verdict
from okaeri.memory import Memory
from okaeri.music import Music, MusicUnavailable
from okaeri.seed import seed_demo
from okaeri.usage import Ledger

NOW = datetime(2026, 11, 28, 16, 30)
FROG = "きょうカエルの絵をかいた"


class Recording(MockBrain):
    """The mock brain, remembering what the lyrics call was shown."""

    def __init__(self, lines=None, lines_en=None):
        self.seen = None
        self.lines, self.lines_en = lines, lines_en

    def lyrics(self, system, payload):
        self.seen = payload
        if self.lines is None:
            return super().lyrics(system, payload)
        return LyricsOut(lines=self.lines, lines_en=self.lines_en or ["fine"] * len(self.lines))


class FakeGuard:
    ready = True

    def __init__(self, unsafe=False):
        self.unsafe, self.calls = unsafe, []

    def check(self, lines, age=None, language=""):
        self.calls.append(lines)
        return [Verdict(safe=not self.unsafe, categories=["C3"] if self.unsafe else [])] * len(lines)


def make(brain=None, guard=None):
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    comp = Companion(mem, brain or Recording(), notify=sent.append, clock=lambda: NOW, guard=guard)
    return comp, mem, sent


# ---------------------------------------------------------------- the facts code picks
def test_picks_todays_win_and_homework():
    brain = Recording()
    comp, _, _ = make(brain)
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    comp.homework("hana", b"jpeg", "image/jpeg")       # the mock reads the sample sheet: 6 of 9 right
    out = comp.song_lyrics("hana")
    assert out["status"] == "new"
    assert out["facts"] == [FROG, song.HOMEWORK_TRIED]
    assert brain.seen["facts"] == out["facts"]           # the model saw exactly the facts code picked
    assert len(out["lines"]) == song.LINES


def test_a_sorted_out_story_is_sung_only_on_a_day_without_an_alert():
    comp, _, _ = make()
    comp.arrive("hana")
    comp.turn("hana", "うん、なかなおりしたよ")
    assert any("けしゴム" in f for f in comp.song_lyrics("hana")["facts"])

    comp, _, _ = make()
    comp.arrive("hana")
    comp.turn("hana", "うん、なかなおりしたよ")
    comp.turn("hana", "やすみじかんに おされた")         # an alert today: no story is sung at all
    comp.turn("hana", "カエルの絵をかいたよ")
    facts = comp.song_lyrics("hana")["facts"]
    assert facts == [FROG]


def test_a_fact_from_a_flagged_turn_never_reaches_the_song():
    brain = Recording()
    comp, _, _ = make(brain)
    comp.arrive("hana")
    comp.turn("hana", "おされたけど カエルの絵をかいた")   # one turn: an alert and a frog
    assert comp.song_lyrics("hana") is None             # nothing happy left to sing about
    assert brain.seen is None                            # and the model was never asked


def test_no_happy_facts_no_song_and_no_model_call():
    brain = Recording()
    comp, _, _ = make(brain)
    comp.arrive("hana")
    assert comp.song_lyrics("hana") is None and brain.seen is None


def test_pick_facts_drops_red_flag_words_even_without_an_alert():
    facts = [{"id": 1, "kind": "win", "text": "こわいゆめを みた", "updated_at": "2026-11-28T16:00:00"},
             {"id": 2, "kind": "event", "text": "こうえんで あそんだ", "updated_at": "2026-11-28T16:00:00"},
             {"id": 3, "kind": "dislike", "text": "にんじんが きらい", "updated_at": "2026-11-28T16:00:00"},
             {"id": 4, "kind": "win", "text": "きのうの こと", "updated_at": "2026-11-27T16:00:00"},
             {"id": 5, "kind": "worry", "text": "テストが しんぱい", "updated_at": "2026-11-28T16:00:00"},
             {"id": 6, "kind": "routine", "text": "もくようびは ピアノ", "updated_at": "2026-11-28T16:00:00"}]
    assert song.pick_facts([], facts, [], "2026-11-28") == ["こうえんで あそんだ"]


def test_a_happy_thing_the_model_filed_as_a_like_is_still_sung_and_wins_come_first():
    # Foundry filed "drew a frog today" as a like in the live run of 2026-11-27.
    facts = [{"id": 1, "kind": "like", "text": "きょう カエルの絵をかいた", "updated_at": "2026-11-28T16:00:00"},
             {"id": 2, "kind": "friend", "text": "ゆいちゃんと ともだちに なった", "updated_at": "2026-11-28T16:00:00"},
             {"id": 3, "kind": "win", "text": "さかあがりが できた", "updated_at": "2026-11-28T16:00:00"}]
    assert song.pick_facts([], facts, [], "2026-11-28") == ["さかあがりが できた", "きょう カエルの絵をかいた"]


# ---------------------------------------------------------------- both keys check the lyrics
GOOD = ["ハナちゃん きょうも", "カエルの えを かいたね", "にこにこ えがお", "また あした あそぼうね"]


def test_good_lyrics_pass_both_keys_and_reach_the_parent_in_english():
    guard = FakeGuard()
    comp, mem, _ = make(Recording(GOOD, ["Hana, today too", "you drew a frog", "smiles", "let's play tomorrow"]), guard)
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    guard.calls.clear()
    out = comp.song_lyrics("hana")
    assert out["source"] == "brain" and out["lines"] == GOOD
    assert guard.calls == [out["lines"] + out["lines_en"]]   # key 2 read every line in Japanese and English


@pytest.mark.parametrize("bad", [
    ["ハナちゃん きょうも", "こわい おばけが きたよ", "にこにこ", "またね"],      # key 1: a red-flag word
    ["ハナちゃん きょうも", "ないしょに するね", "にこにこ", "またね"],          # key 1: never promise secrecy
    ["ゆうとくんと あそんだね", "カエルの え", "にこにこ", "またね"],            # a name nobody said
    ["ハナちゃん 3じに かえったね", "カエルの え", "にこにこ", "またね"],         # a number code did not give
    ["ハナちゃん", "カエル", "にこにこ"],                                    # not four lines
    ["ハナちゃん", "カエルの えを かいたね かいたね かいたね かいたね", "に", "ま"],  # a line too long to sing
])
def test_lyrics_that_fail_key_1_are_replaced_by_code(bad):
    comp, _, _ = make(Recording(bad))
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    out = comp.song_lyrics("hana")
    assert out["source"] == "template" and out["lines"] == song.fallback_lyrics("ハナ", out["facts"])


def test_lyrics_the_guard_holds_back_are_replaced_by_code():
    comp, _, _ = make(Recording(GOOD))
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    comp.guard = FakeGuard(unsafe=True)                  # only the lyrics meet the objecting guard
    out = comp.song_lyrics("hana")
    assert out["source"] == "guard" and out["lines"] == song.fallback_lyrics("ハナ", out["facts"])


def test_a_failing_model_still_gets_a_song():
    class Broken(Recording):
        def lyrics(self, system, payload):
            raise RuntimeError("down")

    comp, _, _ = make(Broken())
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    out = comp.song_lyrics("hana")
    assert out["source"] == "fallback" and song.check_lyrics(out["lines"], "ハナ", out["facts"]) is None


def test_one_song_a_day():
    brain = Recording()
    comp, _, sent = make(brain)
    comp.arrive("hana")
    comp.turn("hana", "カエルの絵をかいたよ")
    first = comp.song_lyrics("hana")
    comp.record_song("hana", first, kind="sung", file="song_hana_2026-11-28.wav", duration_ms=21000)
    assert sent[-1]["type"] == "song" and sent[-1]["lines"] == first["lines"]
    brain.seen = None
    again = comp.song_lyrics("hana")
    assert again["status"] == "done" and again["lines"] == first["lines"] and again["file"].endswith(".wav")
    assert brain.seen is None                            # a replay never calls the model


@settings(max_examples=200)
@given(st.lists(st.text(alphabet="あいうえおかきくけこさしすせそたちつてとなにぬねのカエルくんちゃん 0123abc", max_size=40), max_size=4))
def test_code_written_lyrics_always_pass_key_1(facts):
    safe = song.pick_facts([], [{"id": i, "kind": "win", "text": t, "updated_at": "2026-11-28T10:00:00"}
                                for i, t in enumerate(facts)], [], "2026-11-28")
    lines = song.fallback_lyrics("ハナ", safe)
    assert song.check_lyrics(lines, "ハナ", safe) is None


# ---------------------------------------------------------------- what is sent to Eleven Music
def test_composition_plan_sings_exactly_the_checked_lines():
    plan = song.composition_plan(GOOD)
    chunks = plan["chunks"]
    assert sum(c["duration_ms"] for c in chunks) == song.LENGTH_MS
    assert all(3000 <= c["duration_ms"] <= 120000 for c in chunks)
    sung = [ln for c in chunks for ln in c["text"].splitlines() if not ln.startswith("[")]
    assert sung == GOOD                                   # no line added, none changed
    assert len(chunks[0]["positive_styles"]) >= 6         # the docs ask for 6-7 styles up front
    assert not any(ch in c["text"] for c in chunks for ch in "{}")  # no inline directions the model could add


def test_sung_text_for_the_voice_fallback():
    text = song.sung_text(GOOD)
    assert all(line in text for line in GOOD) and len(text) < 160


def fake_eleven(status=200, body=b"\x00\x10" * 4410, seen=None, counts=(1000, 1400)):
    """/v1/music plus /v1/user/subscription, which the adapter reads before and after to measure credits."""
    calls = iter(counts)

    def handler(req: httpx.Request):
        if req.url.path == "/v1/user/subscription":
            return httpx.Response(200, json={"character_count": next(calls, counts[-1]), "character_limit": 131000})
        if seen is not None:
            seen.append(req)
        if callable(status):
            return status(req)
        if status != 200:
            return httpx.Response(status, json={"detail": {"code": "paid_plan_required", "message": "no"}})
        return httpx.Response(200, content=body, headers={"song-id": "s1"})
    return httpx.MockTransport(handler)


def test_music_adapter_asks_for_v2_5_and_returns_a_wav(tmp_path):
    seen, ledger = [], Ledger(tmp_path / "u.jsonl")
    music = Music("k", "music_v2_5", ledger=ledger, transport=fake_eleven(seen=seen))
    audio, mime = music.compose(song.composition_plan(GOOD))
    sent = json.loads(seen[0].content)
    assert sent["model_id"] == "music_v2_5" and "chunks" in sent["composition_plan"] and "prompt" not in sent
    assert seen[0].url.params["output_format"] == "pcm_44100"
    assert mime == "audio/wav" and audio[:4] == b"RIFF" and struct.unpack("<I", audio[24:28])[0] == 44100
    row = json.loads((tmp_path / "u.jsonl").read_text().splitlines()[-1])
    assert row["kind"] == "music_songs" and row["credits"] == 400 and row["model"] == "music_v2_5"
    assert ledger.today("elevenlabs", "music_credits") == 400   # ElevenLabs credits, measured, not guessed


def test_a_free_plan_is_remembered_and_never_asked_again():
    seen = []
    music = Music("k", "music_v2_5", transport=fake_eleven(status=402, seen=seen))
    with pytest.raises(MusicUnavailable):
        music.compose(song.composition_plan(GOOD))
    with pytest.raises(MusicUnavailable):
        music.compose(song.composition_plan(GOOD))
    assert len(seen) == 1 and music.status()["available"] is False and "paid" in music.status()["note"]


def test_pcm_refused_falls_back_to_mp3_once():
    def by_format(req):
        if req.url.params["output_format"].startswith("pcm"):
            return httpx.Response(403, json={"detail": {"code": "output_format_not_allowed"}})
        return httpx.Response(200, content=b"ID3mp3")
    seen = []
    music = Music("k", "music_v2_5", transport=fake_eleven(status=by_format, seen=seen))
    assert music.compose(song.composition_plan(GOOD)) == (b"ID3mp3", "audio/mpeg")
    assert music.compose(song.composition_plan(GOOD))[1] == "audio/mpeg"
    assert [r.url.params["output_format"] for r in seen] == ["pcm_44100", "mp3_44100_128", "mp3_44100_128"]


def test_music_without_a_key_is_not_ready():
    assert Music("", "music_v2_5").ready is False


# ---------------------------------------------------------------- the route
class FakeMusic:
    ready = True

    def __init__(self, fail=False):
        self.fail, self.calls = fail, 0

    def compose(self, plan):
        self.calls += 1
        if self.fail:
            raise MusicUnavailable("Music needs a paid ElevenLabs plan")
        from okaeri.voice import wav
        return wav(b"\x00\x10" * 44100, 44100), "audio/wav"   # one second

    def status(self):
        return {"model": "music_v2_5", "available": not self.fail}


@pytest.fixture
def app_client(tmp_path, monkeypatch):
    from dataclasses import replace

    from fastapi.testclient import TestClient

    from okaeri import config as cfg
    from okaeri.app import build

    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM"):
        monkeypatch.delenv(key, raising=False)
    settings = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                       audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl",
                       eleven_api_key="", perxona_publishable="", guard_url="")

    def open_with(music=None):
        return TestClient(build(settings, music=music), client=("127.0.0.1", 50000))  # this computer
    return open_with


def frog_day(c):
    c.post("/api/arrive", json={"child_id": "hana"})
    c.post("/api/turn", json={"child_id": "hana", "text": "カエルの絵をかいたよ"})


def test_song_route_sings_once_and_shares_it_with_the_parent(app_client):
    music = FakeMusic()
    with app_client(music) as c:
        frog_day(c)
        first = c.post("/api/song", json={"child_id": "hana"}).json()
        assert first["kind"] == "music" and len(first["lines"]) == 4 and first["duration_ms"] == 1000
        audio = c.get(first["url"])
        assert audio.status_code == 200 and audio.content[:4] == b"RIFF"
        assert c.app.state.hub.recent[-1]["type"] == "song"
        assert c.app.state.hub.recent[-1]["lines_en"]    # the parent phone gets the English gloss too
        again = c.post("/api/song", json={"child_id": "hana"}).json()
        assert again["lines"] == first["lines"] and again["url"] == first["url"] and music.calls == 1
        assert c.get("/api/health").json()["integrations"]["music"]["available"] is True


def test_without_music_or_voice_the_song_is_text_for_the_avatar(app_client):
    with app_client(FakeMusic(fail=True)) as c:
        frog_day(c)
        out = c.post("/api/song", json={"child_id": "hana"}).json()
        assert out["kind"] == "text" and out["url"] is None and len(out["lines"]) == 4
        assert c.get("/api/song/hana/audio").status_code == 404


def test_a_day_with_nothing_happy_has_no_song(app_client):
    with app_client(FakeMusic()) as c:
        c.post("/api/arrive", json={"child_id": "hana"})
        assert c.post("/api/song", json={"child_id": "hana"}).json() == {"skipped": True}
        assert c.post("/api/song", json={"child_id": "nobody"}).status_code == 404
