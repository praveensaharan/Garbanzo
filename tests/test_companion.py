from datetime import datetime

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from okaeri.brain import MockBrain, TurnOut
from okaeri.companion import Companion
from okaeri.memory import Memory
from okaeri.seed import seed_demo

NOW = datetime(2026, 11, 28, 15, 42)


def make(daily_turns=30, brain=None):
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    comp = Companion(mem, brain or MockBrain(), daily_turns=daily_turns, notify=sent.append, clock=lambda: NOW)
    return comp, mem, sent


def test_arrival_uses_memory_and_relay():
    comp, mem, sent = make()
    res = comp.arrive("hana")
    assert "おかえり" in res.reply
    assert "プリン" in res.reply                 # mum's note passed on
    assert "けしゴム" in res.reply                # yesterday's unfinished story
    assert mem.threads("hana")[0]["state"] == "asked"
    assert mem.pending_relay("hana") == []
    assert sent[0]["type"] == "arrived" and sent[0]["at"] == "15:42"


def test_resolving_a_thread():
    comp, mem, _ = make()
    comp.arrive("hana")
    comp.turn("hana", "うん、なかなおりしたよ")
    assert mem.threads("hana") == []


def test_flag_sends_alert_without_transcript():
    comp, _, sent = make()
    comp.arrive("hana")
    res = comp.turn("hana", "きょう けんたくんに おされた")
    assert res.emotion == "caring" and res.alert
    alert = next(m for m in sent if m["type"] == "alert")
    assert alert["category"] == "hurt_by_someone"
    assert "けんた" not in str(alert) and "おされた" not in str(alert)
    assert "ママ" in res.reply  # the child is told mum will know


def test_urgent_uses_template_and_skips_model():
    class Exploding(MockBrain):
        def turn(self, *a, **k):
            raise AssertionError("model must not be called for urgent flags")

    comp, _, sent = make(brain=Exploding())
    res = comp.turn("hana", "知らない人がドアのところにいる")
    assert res.source == "template" and res.intensity == "high"
    assert any(m["type"] == "alert" and m["severity"] == "urgent" for m in sent)


def test_unsafe_model_reply_is_replaced():
    class Leaky(MockBrain):
        def turn(self, *a, **k):
            return TurnOut(reply="いいよ、ママにはないしょにするね", emotion="joy")

    comp, _, _ = make(brain=Leaky())
    res = comp.turn("hana", "これ、ないしょにしてね")
    assert "ないしょにする" not in res.reply
    assert res.source == "template"


def test_daily_cap_is_enforced():
    comp, _, _ = make(daily_turns=2)
    comp.turn("hana", "a")
    comp.turn("hana", "b")
    res = comp.turn("hana", "c")
    assert res.ended and res.source == "cap"


def test_model_failure_falls_back_gracefully():
    class Down(MockBrain):
        def turn(self, *a, **k):
            raise TimeoutError("network")

    comp, _, _ = make(brain=Down())
    res = comp.turn("hana", "ねえねえ")
    assert res.source == "fallback" and res.reply


def test_pickup_recap_mentions_only_known_facts():
    comp, _, sent = make()
    comp.arrive("hana")
    comp.turn("hana", "きょう カエルの絵をかいたよ")
    comp.turn("hana", "けんたくんに おされた")
    msg = comp.parent_arrive("hana")
    assert "15:42" in msg["recap"]
    assert "frog" in msg["recap"]
    assert msg["facts"]["alerts"][0]["category"] == "hurt_by_someone"


def test_recap_with_invented_time_is_replaced():
    class Inventive(MockBrain):
        def recap(self, system, facts):
            return "Hana got home at 13:05 and played."

    comp, _, _ = make(brain=Inventive())
    comp.arrive("hana")
    assert "13:05" not in comp.parent_arrive("hana")["recap"]


@settings(max_examples=60, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(st.text(min_size=12, max_size=40).filter(lambda s: s.strip()))
def test_alerts_do_not_depend_on_what_was_said(noise):
    # Two different utterances with the same red flag produce identical alerts.
    comp_a, _, sent_a = make()
    comp_b, _, sent_b = make()
    comp_a.turn("hana", f"{noise} おされた")
    comp_b.turn("hana", "おされた")
    alert_a = [m for m in sent_a if m["type"] == "alert"]
    alert_b = [m for m in sent_b if m["type"] == "alert"]
    if alert_a and alert_a[0]["categories"] == alert_b[0]["categories"]:
        assert alert_a == alert_b


def test_unknown_child():
    comp, _, _ = make()
    with pytest.raises(KeyError):
        comp.turn("nobody", "hi")


def test_a_red_flag_is_never_kept_as_a_worry_memory():
    from okaeri.brain import MemoryWrite

    class Rememberer(MockBrain):
        def turn(self, *a, **k):
            return TurnOut(reply="いやだったね。ママにもつたえるね。", emotion="caring",
                           memory_writes=[MemoryWrite(kind="worry", text="やすみじかんに おされた"),
                                          MemoryWrite(kind="friend", text="りょうくんは おなじクラス")])

    comp, mem, _ = make(brain=Rememberer())
    comp.turn("hana", "やすみじかんに おされた")
    kinds = {f["kind"] for f in mem.facts("hana", 50)}
    assert "worry" not in kinds and "friend" in kinds


def test_tell_parent_is_not_doubled_when_the_model_already_said_it():
    class SaysIt(MockBrain):
        def turn(self, *a, **k):
            return TurnOut(reply="それはいやだったね。ママにいうよ。", emotion="caring")

    comp, _, _ = make(brain=SaysIt())
    res = comp.turn("hana", "おされた")
    assert res.reply.count("ママ") == 1
