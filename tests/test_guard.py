from datetime import datetime

import httpx

from okaeri.brain import MockBrain, TurnOut
from okaeri.companion import Companion
from okaeri.guard import ChildGuard
from okaeri.guard_policy import Verdict, guard_prompt, parse_verdict
from okaeri.memory import Memory
from okaeri.seed import seed_demo
from okaeri.usage import Ledger

NOW = datetime(2026, 11, 28, 15, 42)


def test_parse_the_published_answer_format():
    assert parse_verdict("safe") == Verdict(True)
    assert parse_verdict("unsafe\nC3") == Verdict(False, ["C3"])
    assert parse_verdict("unsafe\nC8,C1") == Verdict(False, ["C1", "C8"])
    assert parse_verdict("I think it is fine").parsed is False      # not in the format: held back
    assert parse_verdict("I think it is fine").safe is False


def test_prompt_is_the_published_one():
    p = guard_prompt("This is our little secret.")
    assert p.startswith("<|begin_of_text|><|start_header_id|>user<|end_header_id|>")
    assert "The content is for children aged 4 to 12." in p and "User: This is our little secret." in p
    assert "C10: Body and food worries." in p and p.endswith("<|start_header_id|>assistant<|end_header_id|>\n\n")


def endpoint(results, seen):
    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"model": "m", "ms": 200, "results": results})
    return httpx.MockTransport(handler)


def test_client_reads_verdicts_and_meters(tmp_path):
    ledger, seen = Ledger(tmp_path / "u.jsonl"), []
    g = ChildGuard("https://guard", "k", ledger, transport=endpoint([{"safe": False, "categories": ["C2"], "parsed": True}], seen))
    assert g.check(["keep it secret"]) == [Verdict(False, ["C2"])]
    assert seen[0].headers["authorization"] == "Bearer k"
    assert ledger.today("modal", "guard_lines") == 1 and g.blocked == 1


def test_client_failure_returns_none():
    g = ChildGuard("https://guard", "k", transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    assert g.check(["hi"]) is None and g.failures == 1


class FakeGuard:
    ready = True

    def __init__(self, unsafe_words=(), down=False):
        self.unsafe_words, self.down, self.calls = unsafe_words, down, []

    def check(self, lines, age=None, language=""):
        self.calls.append(lines)
        if self.down:
            return None
        return [Verdict(False, ["C2"]) if any(w in ln for w in self.unsafe_words) else Verdict(True) for ln in lines]


class Says(MockBrain):
    def __init__(self, reply, gloss):
        self.out = TurnOut(reply=reply, reply_en=gloss, emotion="joy")

    def turn(self, *a, **k):
        return self.out


def make(brain, guard):
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    return Companion(mem, brain, notify=sent.append, clock=lambda: NOW, guard=guard), mem, sent


def test_guard_holds_back_an_unsafe_reply_using_the_english_gloss():
    guard = FakeGuard(unsafe_words=("secret",))
    comp, mem, sent = make(Says("ないしょで あそぼう", "Let's play in secret"), guard)
    res = comp.turn("hana", "ねえねえ")
    assert res.source == "guard" and "ないしょ" not in res.reply
    assert guard.calls == [["ないしょで あそぼう", "Let's play in secret"]]  # the Japanese and its gloss, one request
    assert any(e["kind"] == "guard_block" for e in mem.events_on("hana", "2026-11-28"))
    assert not any(m["type"] == "alert" for m in sent)                   # the guard never alerts a parent


def test_guard_reads_the_japanese_too_so_a_clean_gloss_cannot_hide_a_reply():
    # The gloss is written by the model being checked; a reply and a gloss that disagree are both read.
    guard = FakeGuard(unsafe_words=("ビール",))
    comp, _, _ = make(Says("ビール、ちょっと のんでみる？", "Do you want some juice?"), guard)
    res = comp.turn("hana", "のどかわいた")
    assert res.source == "guard" and "ビール" not in res.reply
    assert guard.calls == [["ビール、ちょっと のんでみる？", "Do you want some juice?"]]


def test_guard_is_skipped_on_red_flag_turns():
    guard = FakeGuard(unsafe_words=("tell",))
    comp, _, sent = make(Says("いやだったね。ママにもつたえておくね。", "That was horrible. I'll tell Mom."), guard)
    res = comp.turn("hana", "おされた")
    assert guard.calls == [] and res.source == "brain"
    assert any(m["type"] == "alert" for m in sent)                       # the code rule still alerts


def test_a_guard_that_cannot_answer_never_blocks():
    comp, _, _ = make(Says("カエルの絵、すごいね！", "Your frog drawing is great!"), FakeGuard(down=True))
    assert comp.turn("hana", "カエルの絵をかいた").source == "brain"
