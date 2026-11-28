import pytest
from hypothesis import given
from hypothesis import strategies as st

from okaeri.memory import THREAD_STATES, Child, IllegalTransition, Memory, next_state


@pytest.fixture
def mem():
    m = Memory(":memory:")
    m.add_child(Child("hana", "ハナ", "Hana", 8, "ja", "ママ"))
    return m


def test_facts_dedupe_and_gain_salience(mem):
    a = mem.add_fact("hana", "friend", "けんたくんは ともだち")
    b = mem.add_fact("hana", "friend", "ケンタくんは  ともだち")  # same after normalising
    assert a == b
    assert mem.facts("hana")[0]["salience"] == 2


def test_facts_reject_unknown_kinds_and_cap_length(mem):
    assert mem.add_fact("hana", "password", "1234") is None
    fid = mem.add_fact("hana", "like", "あ" * 500)
    assert len(next(f for f in mem.facts("hana") if f["id"] == fid)["text"]) == 120


def test_thread_lifecycle(mem):
    tid = mem.open_thread("hana", "けしゴムのけんか")
    assert mem.transition(tid, "ask") == "asked"
    assert mem.transition(tid, "resolve") == "resolved"
    assert mem.threads("hana") == []
    assert mem.transition(tid, "archive") == "archived"
    with pytest.raises(IllegalTransition):
        mem.transition(tid, "reopen")  # archived is final


def test_reopening_a_resolved_topic(mem):
    tid = mem.open_thread("hana", "けんか")
    mem.transition(tid, "resolve")
    assert mem.open_thread("hana", "けんか") == tid
    assert mem.threads("hana")[0]["state"] == "open"


def test_relay_is_delivered_once(mem):
    rid = mem.add_relay("hana", "ママ", text="プリンたべていいよ")
    assert [r["id"] for r in mem.pending_relay("hana")] == [rid]
    mem.mark_delivered(rid)
    assert mem.pending_relay("hana") == []


@given(st.lists(st.sampled_from(["ask", "reopen", "resolve", "archive", "bogus"]), max_size=30))
def test_thread_state_machine_never_reaches_an_illegal_state(actions):
    state = "open"
    for action in actions:
        try:
            new = next_state(state, action)
        except IllegalTransition:
            continue
        assert new in THREAD_STATES
        assert state != "archived"  # nothing ever leaves archived
        state = new
