"""The "Try it" demo script, rehearsed ahead with the mock brain (okaeri/rail.py): the replies it voices at startup are
exactly the ones the tablet asks for on stage, it never touches the real database or the parent phone, and its child
lines stay in step with web/app.js."""

import re
from datetime import datetime
from pathlib import Path

from okaeri import rail
from okaeri.brain import MockBrain
from okaeri.companion import Companion
from okaeri.memory import Memory
from okaeri.seed import seed_demo

ROOT = Path(__file__).resolve().parents[1]
SHEET = (ROOT / "web" / "img" / "sample-worksheet.jpg").read_bytes()
NOW = datetime(2026, 11, 28, 15, 40)
clock = lambda: NOW  # noqa: E731


def on_stage() -> list[tuple[str, str]]:
    """What the tablet actually gets on a fresh demo afternoon, step by step (door, ただいま, frog, homework, worry)."""
    memory = Memory(":memory:")
    seed_demo(memory, NOW)
    c = Companion(memory, MockBrain(), clock=clock)
    results = [c.arrive("hana", "door"), c.arrive("hana", "voice"), c.turn("hana", rail.FROG),
               c.homework("hana", SHEET, "image/jpeg"), c.turn("hana", rail.PUSHED)]
    return [(r.reply, r.audio_tag) for r in results]


def test_rehearsal_voices_exactly_what_the_tablet_asks_for():
    rehearsed = rail.rehearse(MockBrain(), clock=clock, worksheet=SHEET)
    assert rehearsed == on_stage()


def test_rehearsal_covers_the_personal_greeting_the_frog_the_homework_and_the_worry():
    rehearsed = dict(rail.rehearse(MockBrain(), clock=clock, worksheet=SHEET))
    replies = list(rehearsed)
    assert any("ハナ" in r for r in replies)                     # ただいま: the greeting by name
    assert any("カエル" in r for r in replies)                    # the frog drawing
    assert any("せいかい" in r for r in replies)                  # the homework check
    assert any("つたえ" in r for r in replies)                    # the worry: it says it will tell Mom
    assert all(tag.startswith("[") for tag in rehearsed.values() if tag)


def test_rehearsal_leaves_the_real_database_and_the_parent_phone_alone():
    memory = Memory(":memory:")
    seed_demo(memory, NOW)
    sent = []
    Companion(memory, MockBrain(), clock=clock, notify=sent.append)   # the real companion, untouched
    before = memory.events_on("hana", NOW.date().isoformat())
    rail.rehearse(MockBrain(), clock=clock, worksheet=SHEET)
    assert sent == []
    assert memory.events_on("hana", NOW.date().isoformat()) == before


def test_without_a_worksheet_the_homework_step_is_left_out():
    replies = [r for r, _ in rail.rehearse(MockBrain(), clock=clock)]
    assert not any("せいかい" in r for r in replies)


def test_the_child_lines_match_the_tablets_demo_script():
    app_js = (ROOT / "web" / "app.js").read_text()
    block = re.search(r"const RAIL = \{(.*?)\n\};", app_js, re.S)
    assert block, "RAIL not found in web/app.js"
    for line in (rail.TADAIMA, rail.FROG, rail.PUSHED):
        assert f'handle("{line}")' in block.group(1), f"web/app.js RAIL no longer says {line!r}: update okaeri/rail.py"
