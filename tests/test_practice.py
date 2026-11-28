"""Rule S16 (the door greeting says nothing personal until ただいま) and rule S19 (るすばん れんしゅう)."""

from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from okaeri import config as cfg
from okaeri import practice as drill
from okaeri.app import build
from okaeri.brain import MockBrain
from okaeri.companion import _TADAIMA, Companion
from okaeri.memory import Memory
from okaeri.safety import normalize, reply_is_safe
from okaeri.seed import seed_demo

NOW = datetime(2026, 11, 28, 15, 40)
PERSONAL = ("ハナ", "Hana", "プリン", "けしゴム")   # the name, Mom's note, yesterday's story (seed.py)


class Counting(MockBrain):
    def __init__(self):
        super().__init__()
        self.calls = 0

    def turn(self, *a, **k):
        self.calls += 1
        return super().turn(*a, **k)


class Exploding(MockBrain):
    def turn(self, *a, **k):
        raise AssertionError("the model must not be asked")


def make(brain=None, clock=None):
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    comp = Companion(mem, brain or MockBrain(), notify=sent.append, clock=clock or (lambda: NOW))
    return comp, mem, sent


def personal(text: str) -> bool:
    return any(p in text for p in PERSONAL)


# ── S16: movement can't tell who came in ─────────────────────────────────────────────
def test_door_greeting_says_nothing_personal_and_mom_hears_only_someone_came_in():
    comp, mem, sent = make(Exploding())
    res = comp.arrive("hana", trigger="door")
    assert res.await_tadaima and "おかえり" in res.reply and not personal(res.reply)
    assert mem.pending_relay("hana")                         # Mom's note waits for the child
    assert [m["type"] for m in sent] == ["door"]             # not "Hana got home"
    assert comp.parent_arrive("hana")["facts"]["arrived_at"] is None


def test_tadaima_after_the_door_greeting_gives_the_personal_greeting():
    comp, mem, sent = make()
    comp.arrive("hana", trigger="door")
    res = comp.turn("hana", "ただいまー！")
    assert "プリン" in res.reply and not res.await_tadaima
    assert mem.pending_relay("hana") == []
    assert any(m["type"] == "arrived" and m["trigger"] == "voice" for m in sent)
    assert comp.parent_arrive("hana")["facts"]["arrived_at"] == "15:40"


def test_the_tadaima_button_after_the_door_greeting_greets_personally():
    comp, _, sent = make()
    comp.arrive("hana", trigger="door")
    assert "プリン" in comp.arrive("hana", trigger="button").reply
    assert sent[-1]["type"] == "arrived"


def test_before_tadaima_the_model_is_never_asked():
    brain = Counting()
    comp, _, _ = make(brain)
    comp.arrive("hana", trigger="door")
    res = comp.turn("hana", "こんにちは、だれか いますか")
    assert brain.calls == 0 and res.await_tadaima and not personal(res.reply)


@pytest.mark.parametrize("text, severity", [("しらないひとが ドアの まえに いる", "urgent"), ("きょう おされた", "watch")])
def test_a_red_flag_before_tadaima_still_alerts_without_the_model(text, severity):
    comp, _, sent = make(Exploding())
    comp.arrive("hana", trigger="door")
    res = comp.turn("hana", text)
    assert res.alert and res.alert["severity"] == severity and res.source == "template"
    assert any(m["type"] == "alert" for m in sent) and not personal(res.reply)


def test_walking_past_again_after_a_door_greeting_is_ignored():
    now = [NOW]
    comp, _, _ = make(clock=lambda: now[0])
    comp.arrive("hana", trigger="door")
    now[0] += timedelta(minutes=10)
    assert comp.arrive("hana", trigger="door") is None


def test_without_the_door_watcher_nothing_changes():
    comp, _, _ = make()
    comp.arrive("hana")                       # the ただいま button
    assert not comp.turn("hana", "カエルの えを かいたよ").await_tadaima


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.text(max_size=40))
def test_property_nothing_personal_is_said_before_tadaima(text):
    assume(not _TADAIMA.search(normalize(text)))
    comp, _, _ = make()
    comp.arrive("hana", trigger="door")
    assert not personal(comp.turn("hana", text).reply)


# ── S19: るすばん れんしゅう ─────────────────────────────────────────────────────────────
def test_every_scenario_has_exactly_one_safe_answer_and_safe_lines():
    assert set(drill.ORDER) == set(drill.SCENARIOS)
    for sc in drill.SCENARIOS.values():
        assert sum(c.correct for c in sc.choices) == 1, sc.id
        assert len({c.id for c in sc.choices}) == len(sc.choices)
    for line in drill.all_lines():
        assert reply_is_safe(line.format(parent="ママ")), line   # key 1 holds for our own script too


def test_a_wrong_pick_gets_another_try_and_tells_no_one():
    comp, mem, sent = make(Exploding())
    plan = comp.practice_start("hana")
    assert plan["scenario"] == "intercom" and plan["sound"] == "doorbell" and len(plan["choices"]) == 3
    res = comp.practice_answer("hana", "intercom", "open")
    assert res.practice == {"done": False, "correct": False, "choice": "open"}
    assert res.reply.endswith(drill.TRY_AGAIN) and res.emotion == "caring"
    assert sent == [] and mem.count_events("hana", "2026-11-28", "practice") == 0


def test_the_right_pick_ends_it_and_mom_gets_the_outcome_and_first_pick():
    comp, mem, sent = make(Exploding())
    comp.practice_start("hana")
    comp.practice_answer("hana", "intercom", "open")
    res = comp.practice_answer("hana", "intercom", "quiet")
    assert res.practice["done"] and res.emotion == "admiration" and "つたえておくね" in res.reply
    msg = sent[-1]
    assert msg["type"] == "practice" and msg["first_ok"] is False and msg["tries"] == 2
    assert "First pick: open the door" in msg["line"] and "Worth going over" in msg["line"]
    assert any(f["kind"] == "win" and "インターホン" in f["text"] for f in mem.facts("hana"))
    recap = comp.parent_arrive("hana")
    assert "Home-alone practice: the intercom rings." in comp._template_recap("Hana", recap["facts"])
    assert recap["facts"]["practised"][0]["go_over"] is True


def test_right_first_time():
    comp, _, sent = make()
    comp.practice_start("hana")
    comp.practice_answer("hana", "intercom", "quiet")
    assert sent[-1]["first_ok"] is True and "first time" in sent[-1]["line"]


def test_practice_never_alerts_but_a_real_red_flag_during_it_still_does():
    comp, mem, sent = make()
    comp.arrive("hana")
    comp.practice_start("hana")
    comp.practice_answer("hana", "intercom", "quiet")
    assert not any(m["type"] == "alert" for m in sent)
    comp.practice_start("hana")
    res = comp.turn("hana", "ほんとに しらないひとが きた")
    assert res.alert and res.alert["severity"] == "urgent"


def test_scenarios_rotate_and_stop_after_the_daily_limit():
    comp, _, _ = make()
    seen = []
    for _ in range(drill.PER_DAY):
        plan = comp.practice_start("hana")
        seen.append(plan["scenario"])
        right = drill.SCENARIOS[plan["scenario"]].right.id
        comp.practice_answer("hana", plan["scenario"], right)
    assert seen == list(drill.ORDER)
    assert comp.practice_start("hana") is None
    assert comp.practice_start("hana", "intercom") is None       # asking by name doesn't get round the limit


def test_answers_for_a_practice_that_isnt_running_or_a_choice_not_on_the_card():
    comp, _, _ = make()
    with pytest.raises(drill.NotStarted):
        comp.practice_answer("hana", "intercom", "quiet")
    comp.practice_start("hana", "lock")
    with pytest.raises(drill.NotStarted):
        comp.practice_answer("hana", "intercom", "quiet")
    with pytest.raises(ValueError):
        comp.practice_answer("hana", "lock", "dance")
    with pytest.raises(ValueError):
        comp.practice_start("hana", "earthquake")                 # not a scenario we teach


# ── the API ──────────────────────────────────────────────────────────────────────────
@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    for key in ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "PERXONA_CONNECT_PUBLISHABLE_KEY", "OKAERI_LLM"):
        monkeypatch.delenv(key, raising=False)
    settings_ = replace(cfg.load(tmp_path / "none.env"), llm_provider="mock", db_path=tmp_path / "t.db",
                        audio_dir=tmp_path / "audio", ledger_path=tmp_path / "usage.jsonl",
                        eleven_api_key="", perxona_publishable="")
    with TestClient(build(settings_), client=("127.0.0.1", 50000)) as c:
        yield c


def test_practice_api_round_trip_reaches_the_parent_feed(client):
    with client.websocket_connect("/ws/parent") as ws:
        plan = client.post("/api/practice", json={"child_id": "hana"}).json()
        assert plan["intro"]["reply"] and plan["cue"]["reply"] and plan["caller"]
        wrong = client.post("/api/practice/answer", json={"child_id": "hana", "scenario": plan["scenario"], "choice": "tell"})
        assert wrong.status_code == 200 and wrong.json()["practice"]["done"] is False
        right = client.post("/api/practice/answer", json={"child_id": "hana", "scenario": plan["scenario"], "choice": "quiet"})
        assert right.json()["practice"]["done"] is True
        msg = ws.receive_json()
        assert msg["type"] == "practice" and "answer" in msg["line"]


def test_practice_api_errors(client):
    assert client.post("/api/practice/answer", json={"child_id": "hana", "scenario": "intercom", "choice": "quiet"}).status_code == 409
    assert client.post("/api/practice", json={"child_id": "nobody"}).status_code == 404
    assert client.post("/api/practice", json={"child_id": "hana", "scenario": "earthquake"}).status_code == 400
    client.post("/api/practice", json={"child_id": "hana"})
    assert client.post("/api/practice/answer", json={"child_id": "hana", "scenario": "intercom", "choice": "x"}).status_code == 400


def test_door_arrival_api_waits_for_tadaima(client):
    res = client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"}).json()
    assert res["await_tadaima"] is True and "ハナ" not in res["reply"]
    res = client.post("/api/turn", json={"child_id": "hana", "text": "ただいま"}).json()
    assert res["await_tadaima"] is False and "おかえり" in res["reply"]


# ── context: the weather at home and the day of the week ─────────────────────────────
from okaeri import weather as wx  # noqa: E402

RAINY = {"current": {"temperature_2m": 11.6, "apparent_temperature": 9.2, "weather_code": 63, "precipitation": 1.2},
         "daily": {"temperature_2m_max": [13.1], "precipitation_probability_max": [90]}}


def test_weather_reading_is_parsed_into_a_few_plain_facts():
    r = wx.parse(RAINY)
    assert r == {"now": "あめ", "now_en": "rain", "kind": "wet", "temp_c": 12, "feels_c": 9, "max_c": 13,
                 "rain_chance_today": 90}
    hot = wx.parse({"current": {"temperature_2m": 33, "apparent_temperature": 37, "weather_code": 0}})
    assert hot["kind"] == "hot" and wx.parse({}) is None


def test_the_model_sees_the_weather_and_weekday_and_code_never_sends_a_child_out_in_the_rain():
    seen = []

    class Peek(MockBrain):
        def turn(self, system, context, utterance):
            seen.append(context)
            return super().turn(system, context, utterance)

    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    comp = Companion(mem, Peek(), daily_turns=1, clock=lambda: NOW, weather=lambda: wx.parse(RAINY))
    comp.arrive("hana")
    assert seen[0]["weather"] == {"now": "あめ", "temp_c": 12, "feels_c": 9, "kind": "wet"}
    assert seen[0]["weekday"] == "どようび"                       # 2026-11-28 is a Saturday
    comp.turn("hana", "ねえねえ")
    wrap = comp.turn("hana", "もっと はなそう")                     # over the daily limit
    assert wrap.ended and "そと" in wrap.reply and "あめだから" in wrap.reply and "あそぶ" not in wrap.reply


def test_without_a_reading_the_context_has_no_weather():
    comp, _, _ = make()
    assert "weather" not in comp._context("hana")


def test_every_scripted_line_is_voiced_ahead_with_the_tag_the_director_gives_it():
    comp, _, _ = make()
    lines = comp.scripted_lines("hana")
    texts = {t for t, _ in lines}
    plan = comp.practice_start("hana")
    assert plan["intro"]["reply"] in texts and plan["cue"]["reply"] in texts
    assert (plan["cue"]["reply"], plan["cue"]["audio_tag"]) in lines
    wrong = comp.practice_answer("hana", "intercom", "open")
    assert (wrong.reply, wrong.audio_tag) in lines
    door = make()[0].arrive("hana", trigger="door")
    assert (door.reply, door.audio_tag) in lines


def test_demo_reset_gives_the_next_judge_a_fresh_afternoon(client):
    client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"})
    assert client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"}).json() == {"skipped": True}
    assert client.post("/api/demo/reset", json={}).json() == {"ok": True}
    again = client.post("/api/arrive", json={"child_id": "hana", "trigger": "door"}).json()
    assert again.get("await_tadaima") is True                     # the door greets again
    home = client.post("/api/turn", json={"child_id": "hana", "text": "ただいま"}).json()
    assert "プリン" in home["reply"]                               # Mom's note is back


def test_judge_view_shows_the_tablet_and_moms_phone_side_by_side(client):
    page = client.get("/demo")
    assert page.status_code == 200 and 'id="tablet"' in page.text and 'id="phone"' in page.text
    assert 'ensureLogin("parent")' in page.text      # one passcode: parent access covers the tablet
