from datetime import datetime, timedelta
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from okaeri import homework as hw
from okaeri.brain import MockBrain, TurnOut, WorksheetOut, WorksheetRow
from okaeri.companion import Companion
from okaeri.memory import Memory
from okaeri.seed import seed_demo

NOW = datetime(2026, 11, 28, 16, 5)
SHEET = MockBrain().read_worksheet("", b"", "image/jpeg")


# ── code works out the answers ──────────────────────────────────────────────────
@pytest.mark.parametrize("expr,value", [
    ("7+8", 15), ("23 − 9", 14), ("6×7", 42), ("９×６", 54), ("17÷5", Fraction(17, 5)), ("(3+4)*2", 14),
    ("0.5+0.25", Fraction(3, 4)), ("12 x 3 =", 36), ("-4+10", 6),
])
def test_evaluate(expr, value):
    assert hw.evaluate(expr) == value


@pytest.mark.parametrize("bad", ["__import__('os')", "2**10", "1/0", "abs(3)", "9" * 9 + "+1", "", "a+b", "1+" * 30 + "1"])
def test_evaluate_refuses_anything_but_a_sum(bad):
    with pytest.raises((ValueError, SyntaxError)):
        hw.evaluate(bad)


def test_the_sample_sheet():
    report = hw.grade([r.model_dump() for r in SHEET.items])
    marks = {i.label: i.status for i in report.items}
    assert marks["(2)"] == "wrong" and marks["(4)"] == "wrong" and marks["(9)"] == "blank"
    assert marks["(8)"] == "right"                                    # 17 ÷ 5 = 3 あまり 2
    assert report.count("right") == 6 and report.checked == 9
    assert {i.problem: i.correct for i in report.to_look_at} == {"23 − 9": "14", "9 × 6": "54", "46 + 37": "83"}
    assert report.summary() == {"total": 9, "right": 6, "wrong": 2, "blank": 1, "unsure": 0, "to_practise": ["23 − 9", "9 × 6"]}


@pytest.mark.parametrize("expr,answer,status", [
    ("17/5", "3あまり2", "right"), ("17/5", "3 r 2", "right"), ("17/5", "3.4", "right"), ("17/5", "3 あまり 1", "wrong"),
    ("12/4", "3", "right"), ("12/4", "3 あまり 0", "wrong"), ("7+8", "１５", "right"), ("7+8", "15こ", "right"),
    ("7+8", "?", "unsure"), ("7+8", "~~", "unsure"), ("7+", "15", "unsure"), ("1/2+1/4", "3/4", "right"),
])
def test_answers_the_way_children_write_them(expr, answer, status):
    assert hw.grade_item("(1)", expr, answer).status == status


@given(st.integers(0, 999), st.integers(0, 999), st.sampled_from("+-*"))
def test_marking_matches_arithmetic(a, b, op):
    expr = f"{a}{op}{b}"
    truth = a + b if op == "+" else a - b if op == "-" else a * b
    assert hw.grade_item("", expr, str(truth)).status == "right"
    assert hw.grade_item("", expr, str(truth + 1)).status == "wrong"


@given(st.text(max_size=40), st.text(max_size=20))
def test_never_crashes_and_never_calls_unreadable_wrong(expr, answer):
    item = hw.grade_item("x", expr, answer)
    assert item.status in {"right", "wrong", "blank", "unsure"}
    if item.status == "wrong":
        hw.parse_answer(answer)  # a wrong mark always comes from an answer code could read


# ── the reply never gives the answer away ──────────────────────────────────────────
def test_hint_leaks():
    report = hw.grade([r.model_dump() for r in SHEET.items])
    assert hw.hint_leaks("(2) は 14 だよ！", report)
    assert hw.hint_leaks("23-9 は じゅうよん！", report)
    assert hw.hint_leaks("９×６は５４", report)
    assert not hw.hint_leaks("6もん せいかい！23 から 10 を ひいて、1 を たしてみよう。", report)
    assert not hw.hint_leaks("15 も 42 も せいかい！", report)          # answers it already got right are fine


def test_template_reply_hints_without_the_answer():
    report = hw.grade([r.model_dump() for r in SHEET.items])
    text = hw.template_reply(report)
    assert "9もん中 6もん せいかい" in text and "23 ひく 9" in text and "10を ひいて、1を たして" in text
    assert not hw.hint_leaks(text, report)
    all_right = hw.grade([{"label": "(1)", "expression": "2+2", "child_answer": "4"}])
    assert "ぜんぶ せいかい" in hw.template_reply(all_right)


# ── the companion: model reads, code marks, the parent gets counts ─────────────────
class Reader(MockBrain):
    def __init__(self, reply="9もん中 6もん せいかい！がんばったね。", sheet=SHEET, fail=False):
        self.reply, self.sheet, self.fail, self.contexts = reply, sheet, fail, []

    def read_worksheet(self, system, image, mime):
        if self.fail:
            raise RuntimeError("vision down")
        return self.sheet

    def turn(self, system, context, utterance):
        self.contexts.append(context)
        return TurnOut(reply=self.reply, reply_en="Six right! Try taking 10 from 23 and adding 1.", emotion="admiration")


def make(brain, clock=lambda: NOW):
    mem = Memory(":memory:")
    seed_demo(mem, NOW)
    sent = []
    return Companion(mem, brain, notify=sent.append, clock=clock), mem, sent


def test_homework_marks_by_code_and_tells_the_parent_counts():
    brain = Reader()
    comp, mem, sent = make(brain)
    res = comp.homework("hana", b"jpeg", "image/jpeg")
    assert res.source == "brain" and res.homework["right"] == 6 and res.homework["total"] == 9
    assert all("correct" not in i for i in res.homework["items"])          # the tablet gets marks, not answers
    assert brain.contexts[0]["homework"] == {"total": 9, "right": 6, "blank": 0 + 1}   # the model never sees an answer
    assert res.reply.startswith("9もん中 6もん せいかい！") and "10を ひいて" in res.reply   # its cheer, then code's hint
    card = next(m for m in sent if m["type"] == "homework")
    assert card["right"] == 6 and card["to_practise"] == ["23 − 9", "9 × 6"]
    assert any(e["kind"] == "homework" for e in mem.events_on("hana", "2026-11-28"))


def test_a_reply_that_gives_the_answer_away_is_replaced():
    comp, _, _ = make(Reader(reply="おしい！23-9 は 14 だよ。"))
    res = comp.homework("hana", b"jpeg", "image/jpeg")
    assert res.source == "template" and "14" not in res.reply


@pytest.mark.parametrize("item", [
    ("7+8", "14"), ("23-9", "16"), ("9*6", "56"), ("46+37", "73"), ("50-17", "43"), ("17/5", "4"), ("12*3", "30"),
    ("(3+4)*2", "15"), ("81-27", "64"),
])
def test_code_hints_never_contain_the_answer(item):
    report = hw.grade([{"label": "(1)", "expression": item[0], "child_answer": item[1]}])
    assert report.items[0].status == "wrong"
    assert not hw.hint_leaks(hw.hint_for(report.items[0]), report)


@given(st.integers(0, 99), st.integers(1, 99), st.sampled_from("+-*/"))
def test_no_hint_ever_gives_an_answer_away(a, b, op):
    report = hw.grade([{"label": "(1)", "expression": f"{a}{op}{b}", "child_answer": "999999"}])
    assert not hw.hint_leaks(hw.hint_for(report.items[0]), report)


def test_unreadable_or_other_homework_is_said_plainly():
    comp, _, sent = make(Reader(fail=True))
    assert comp.homework("hana", b"x", "image/jpeg").source == "fallback"
    comp, _, _ = make(Reader(sheet=WorksheetOut(sheet="other", items=[])))
    assert "けいさん" in comp.homework("hana", b"x", "image/jpeg").reply
    assert not any(m["type"] == "homework" for m in sent)


def test_everything_right_is_a_win_and_reaches_the_recap():
    sheet = WorksheetOut(sheet="arithmetic", items=[WorksheetRow(label="(1)", expression="6*7", child_answer="42")])
    comp, mem, _ = make(Reader(reply="ぜんぶ せいかい！", sheet=sheet))
    comp.homework("hana", b"x", "image/jpeg")
    assert any("ぜんぶ せいかい" in f["text"] for f in mem.facts("hana"))
    recap = comp.parent_arrive("hana")
    assert recap["facts"]["homework"]["right"] == 1 and "1 of 1 sums right" in recap["recap"]


# ── speaks first: the door watcher's arrival ────────────────────────────────────────
def test_door_arrival_greets_once_then_waits():
    now = [NOW]
    comp, mem, sent = make(MockBrain(), clock=lambda: now[0])
    first = comp.arrive("hana", trigger="door")
    assert first and "おかえり" in first.reply and first.await_tadaima and sent[0]["type"] == "door"
    now[0] += timedelta(minutes=5)
    assert comp.arrive("hana", trigger="door") is None                    # walking past again is not an arrival
    assert comp.arrive("hana", trigger="button") is not None              # pressing ただいま always greets
    now[0] += timedelta(minutes=31)
    assert comp.arrive("hana", trigger="door") is not None
